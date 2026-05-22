"""
System Payment — microservicio que se comunica con MercadoPago.

Funciones:
  - POST /generate-link    → crea una preferencia de pago en MP y la guarda en BD
  - GET  /payment-status/{external_reference}  → estado consolidado de un pago
  - Worker en background: consume Redis 'mp_notifications', consulta MP para
    confirmar el estado real, persiste la transacción en la DB pagos y notifica
    al Core vía POST http://core:8080/webhook-payment.
"""

import os
import json
import asyncio
import logging
import httpx
import asyncpg
import redis.asyncio as aioredis

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

logger = logging.getLogger("payment-system")
logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(message)s")

# ── Configuración ────────────────────────────────────────────────────────────
PAYMENT_PORT     = int(os.getenv("SYSTEM_PAYMENT_PORT", 8003))
MP_ACCESS_TOKEN  = os.getenv("MP_ACCESS_TOKEN", "")
MP_API_BASE      = "https://api.mercadopago.com"
PAYMENT_CURRENCY = os.getenv("PAYMENT_CURRENCY", "PEN")
PUBLIC_BASE_URL  = os.getenv("PUBLIC_BASE_URL", "")  # url ngrok del webhook MP
CORE_URL         = os.getenv("CORE_URL", "http://core:8080")

REDIS_HOST     = os.getenv("REDIS_HOST", "redis")
REDIS_PORT     = int(os.getenv("REDIS_PORT", 6379))
REDIS_PASSWORD = os.getenv("REDIS_PASSWORD", "")

DB_PAYMENTS = {
    "host":     os.getenv("DB_PAYMENTS_HOST", "db_payments"),
    "port":     int(os.getenv("DB_PAYMENTS_PORT", 5432)),
    "user":     os.getenv("DB_PAYMENTS_USER", "pay_user"),
    "password": os.getenv("DB_PAYMENTS_PASSWORD", ""),
    "database": os.getenv("DB_PAYMENTS_NAME", "payments"),
}

app = FastAPI(title="System Payment — Centro de Idiomas")


# ── Modelos ──────────────────────────────────────────────────────────────────

class GenerateLinkReq(BaseModel):
    external_reference: str
    amount: float
    currency: str = "PEN"
    description: str = "Matrícula Centro de Idiomas"
    payer_email: str | None = None
    enrollment_id: int | None = None


# ── Endpoints ────────────────────────────────────────────────────────────────

@app.get("/health")
async def health():
    return {"status": "ok", "mp_token_set": bool(MP_ACCESS_TOKEN)}


@app.get("/")
async def root():
    return {"service": "payment-system", "port": PAYMENT_PORT}


@app.post("/generate-link")
async def generate_link(req: GenerateLinkReq):
    if not MP_ACCESS_TOKEN:
        raise HTTPException(status_code=500, detail="MP_ACCESS_TOKEN no configurado")

    # 1) Crear preferencia en Mercado Pago
    pref_payload = {
        "items": [
            {
                "title":       req.description,
                "quantity":    1,
                "currency_id": req.currency or PAYMENT_CURRENCY,
                "unit_price":  float(req.amount),
            }
        ],
        "external_reference": req.external_reference,
        "notification_url":   (f"{PUBLIC_BASE_URL}/webhook" if PUBLIC_BASE_URL else None),
    }
    if req.payer_email:
        pref_payload["payer"] = {"email": req.payer_email}
    # Limpiar keys None
    pref_payload = {k: v for k, v in pref_payload.items() if v is not None}

    headers = {"Authorization": f"Bearer {MP_ACCESS_TOKEN}",
               "Content-Type":  "application/json"}
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(f"{MP_API_BASE}/checkout/preferences",
                                     json=pref_payload, headers=headers)
        if resp.status_code >= 400:
            logger.error("[MP] preferences %s: %s", resp.status_code, resp.text[:400])
            raise HTTPException(status_code=502, detail=resp.text)
        data = resp.json()
    except httpx.HTTPError as e:
        logger.exception("[MP] error HTTP: %s", e)
        raise HTTPException(status_code=502, detail=str(e))

    link = data.get("init_point") or data.get("sandbox_init_point")
    preference_id = data.get("id")

    # 2) Persistir en DB pagos
    try:
        pool = await asyncpg.create_pool(**DB_PAYMENTS, min_size=1, max_size=2)
        try:
            async with pool.acquire() as conn:
                await conn.execute(
                    "INSERT INTO payment_links (external_reference, preference_id, link, amount, "
                    "currency, enrollment_id, payer_email) "
                    "VALUES ($1, $2, $3, $4, $5, $6, $7) "
                    "ON CONFLICT (external_reference) DO UPDATE "
                    "SET preference_id = EXCLUDED.preference_id, link = EXCLUDED.link, "
                    "    amount = EXCLUDED.amount",
                    req.external_reference, preference_id, link,
                    float(req.amount), req.currency, req.enrollment_id, req.payer_email,
                )
        finally:
            await pool.close()
    except Exception as e:
        logger.warning("[MP] no se pudo persistir en db_payments: %s", e)

    return {
        "ok":                 True,
        "preference_id":      preference_id,
        "link":               link,
        "amount":             float(req.amount),
        "currency":           req.currency,
        "external_reference": req.external_reference,
    }


@app.get("/payment-status/{external_reference}")
async def payment_status(external_reference: str):
    """Devuelve el estado más reciente del pago consultando la DB de transacciones."""
    try:
        pool = await asyncpg.create_pool(**DB_PAYMENTS, min_size=1, max_size=2)
        try:
            async with pool.acquire() as conn:
                row = await conn.fetchrow(
                    "SELECT payment_id, status, amount, currency, date_approved, payment_method "
                    "FROM transacciones WHERE external_reference = $1 "
                    "ORDER BY created_at DESC LIMIT 1",
                    external_reference,
                )
                if not row:
                    return {"status": "not_found", "external_reference": external_reference}
                return {**dict(row), "external_reference": external_reference}
        finally:
            await pool.close()
    except Exception as e:
        logger.exception("[STATUS] error: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


# ── Worker: procesa notificaciones MP encoladas en Redis ────────────────────

async def _verify_mp_payment(payment_id: str) -> dict | None:
    if not MP_ACCESS_TOKEN:
        return None
    headers = {"Authorization": f"Bearer {MP_ACCESS_TOKEN}"}
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(f"{MP_API_BASE}/v1/payments/{payment_id}", headers=headers)
        if resp.status_code != 200:
            logger.warning("[MP VERIFY] %s -> %s", payment_id, resp.status_code)
            return None
        return resp.json()
    except Exception as e:
        logger.warning("[MP VERIFY] %s err: %s", payment_id, e)
        return None


async def _persist_transaction(data: dict):
    """Guarda la transacción en la DB de pagos."""
    try:
        pool = await asyncpg.create_pool(**DB_PAYMENTS, min_size=1, max_size=2)
        try:
            async with pool.acquire() as conn:
                await conn.execute(
                    "INSERT INTO transacciones (payment_id, external_reference, status, amount, "
                    "currency, date_approved, payment_method, payer_email, raw) "
                    "VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9) "
                    "ON CONFLICT (payment_id) DO UPDATE "
                    "SET status = EXCLUDED.status, date_approved = EXCLUDED.date_approved, "
                    "    updated_at = NOW()",
                    str(data.get("id")),
                    data.get("external_reference"),
                    data.get("status"),
                    float(data.get("transaction_amount") or 0),
                    data.get("currency_id"),
                    data.get("date_approved"),
                    data.get("payment_method_id"),
                    (data.get("payer") or {}).get("email"),
                    json.dumps(data),
                )
        finally:
            await pool.close()
    except Exception as e:
        logger.warning("[PERSIST] error: %s", e)


async def _notify_core(payment_id: str, status: str, external_reference: str | None,
                       amount: float | None):
    """Notifica al Core sobre el cambio de estado del pago."""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            await client.post(f"{CORE_URL}/webhook-payment", json={
                "payment_id":         str(payment_id),
                "status":             status,
                "external_reference": external_reference,
                "amount":             amount,
            })
    except Exception as e:
        logger.warning("[NOTIFY CORE] error: %s", e)


async def _worker_loop():
    logger.info("[WORKER] iniciado")
    r = aioredis.Redis(host=REDIS_HOST, port=REDIS_PORT,
                       password=REDIS_PASSWORD, decode_responses=True)
    try:
        await r.ping()
    except Exception as e:
        logger.error("[WORKER] no se pudo conectar a Redis: %s", e)
        return

    while True:
        try:
            popped = await r.brpop("mp_notifications", timeout=5)
            if not popped:
                continue
            _, payload_str = popped
            payload = json.loads(payload_str)

            qs   = payload.get("query") or {}
            body = payload.get("body")  or {}

            # MP envía el id por query (data.id) o por body (data.id)
            payment_id = qs.get("data.id") or (body.get("data") or {}).get("id")
            if not payment_id:
                logger.warning("[WORKER] notificación sin payment_id: %s", payload)
                continue

            data = await _verify_mp_payment(str(payment_id))
            if not data:
                continue

            status = data.get("status")
            ext_ref = data.get("external_reference")
            amount  = float(data.get("transaction_amount") or 0)

            logger.info("[WORKER] payment %s -> %s (ref=%s)", payment_id, status, ext_ref)
            await _persist_transaction(data)
            await _notify_core(payment_id, status, ext_ref, amount)

        except Exception as e:
            logger.exception("[WORKER] error: %s", e)
            await asyncio.sleep(2)


@app.on_event("startup")
async def _startup():
    asyncio.create_task(_worker_loop())

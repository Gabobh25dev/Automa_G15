"""
Webhook de Mercado Pago.
Recibe notificaciones (IPN/webhooks) y las encola en Redis 'mp_notifications'
para que el worker de system_payment las procese.
"""

import os
import json
import logging
import redis
from fastapi import FastAPI, Request

logger = logging.getLogger("payment-webhook")
logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(message)s")

REDIS_HOST     = os.getenv("REDIS_HOST",     "redis")
REDIS_PORT     = int(os.getenv("REDIS_PORT", 6379))
REDIS_PASSWORD = os.getenv("REDIS_PASSWORD", "")
WEBHOOK_PORT   = int(os.getenv("WEBHOOK_PAYMENT_PORT", 8002))

app = FastAPI(title="MercadoPago Webhook — Centro de Idiomas")
_r  = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, password=REDIS_PASSWORD,
                  decode_responses=True)


@app.get("/health")
async def health():
    try:
        _r.ping()
        return {"status": "ok", "redis": "ok"}
    except Exception as e:
        return {"status": "degraded", "redis": str(e)}


@app.get("/")
async def root():
    return {"service": "payment-webhook", "port": WEBHOOK_PORT}


@app.post("/webhook")
@app.post("/webhook/mercadopago")
async def receive(request: Request):
    """
    Recibe la notificación de MP. MP envía dos tipos de payload:
      - Por query string: ?type=payment&data.id=12345
      - Por body JSON: {"type":"payment", "data": {"id": "12345"}}
    Encolamos lo que recibamos en Redis y respondemos 200 OK rápido
    (MP reintenta si tarda).
    """
    qs   = dict(request.query_params)
    body = None
    try:
        body = await request.json()
    except Exception:
        try:
            raw = await request.body()
            body = {"raw": raw.decode("utf-8", errors="ignore")}
        except Exception:
            body = {}

    payload = {"query": qs, "body": body}
    try:
        _r.lpush("mp_notifications", json.dumps(payload))
        logger.info("[MP WEBHOOK] payload encolado: type=%s id=%s",
                    qs.get("type") or (body or {}).get("type"),
                    qs.get("data.id") or ((body or {}).get("data") or {}).get("id"))
    except Exception as e:
        logger.exception("[MP WEBHOOK] error encolando: %s", e)

    return {"status": "received"}

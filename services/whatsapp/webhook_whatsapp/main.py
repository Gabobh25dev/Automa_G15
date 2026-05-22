"""
WhatsApp Webhook Receiver
- Verifica la firma de Meta (sha256).
- Acepta el handshake GET de verificación de Meta.
- Encola el payload completo en Redis (lista 'whatsapp_in') para que el Core lo procese.
"""

import os
import hmac
import hashlib
import json
import logging

from fastapi import FastAPI, Request, Header, HTTPException
from fastapi.responses import Response
import redis

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("whatsapp-webhook")

app = FastAPI(title="WhatsApp Webhook — Centro Idiomas")

redis_client = redis.Redis(
    host=os.getenv('REDIS_HOST', 'redis'),
    port=int(os.getenv('REDIS_PORT', 6379)),
    password=os.getenv('REDIS_PASSWORD'),
    db=0,
    decode_responses=True,
)

WHATSAPP_APP_SECRET = os.getenv('WHATSAPP_APP_SECRET')
WA_VERIFY_TOKEN     = os.getenv('WA_VERIFY_TOKEN', '')

if not WHATSAPP_APP_SECRET:
    logger.warning("WHATSAPP_APP_SECRET no configurado — no se validará la firma de Meta")
if not WA_VERIFY_TOKEN:
    logger.warning("WA_VERIFY_TOKEN no configurado — la verificación de Meta fallará")


@app.get("/webhook")
async def whatsapp_webhook_verify(request: Request):
    """Handshake GET que Meta usa para validar el endpoint."""
    hub_mode      = request.query_params.get("hub.mode", "")
    hub_token     = request.query_params.get("hub.verify_token", "")
    hub_challenge = request.query_params.get("hub.challenge", "")

    logger.info(f"[WA WEBHOOK] Verificación recibida — mode={hub_mode}")

    if hub_mode == "subscribe" and hub_token == WA_VERIFY_TOKEN:
        logger.info("[WA WEBHOOK] Verificación exitosa")
        return Response(content=hub_challenge, status_code=200, media_type="text/plain")

    logger.warning("[WA WEBHOOK] Verificación fallida — token no coincide")
    raise HTTPException(status_code=403, detail="Verification failed")


@app.post("/webhook")
async def whatsapp_webhook(
    request: Request,
    x_hub_signature_256: str = Header(None),
):
    """Recibe los mensajes entrantes de WhatsApp y los encola en Redis."""
    body = await request.body()
    logger.info(f"[WA WEBHOOK] Payload recibido ({len(body)} bytes)")

    # Validar firma sha256
    if WHATSAPP_APP_SECRET:
        expected = "sha256=" + hmac.new(
            WHATSAPP_APP_SECRET.encode("utf-8"), body, hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(expected, x_hub_signature_256 or ""):
            logger.warning("[WA WEBHOOK] Firma inválida")
            raise HTTPException(status_code=403, detail="Invalid signature")

    try:
        json.loads(body)  # validar que sea JSON
    except json.JSONDecodeError as e:
        logger.error(f"[WA WEBHOOK] JSON inválido: {e}")
        raise HTTPException(status_code=400, detail="Invalid JSON")

    redis_client.lpush("whatsapp_in", body.decode("utf-8"))
    logger.info("[WA WEBHOOK] Mensaje encolado en 'whatsapp_in'")

    return {"status": "ok"}


@app.get("/health")
async def health_check():
    try:
        redis_client.ping()
        return {"status": "healthy"}
    except Exception:
        raise HTTPException(status_code=503, detail="redis unreachable")

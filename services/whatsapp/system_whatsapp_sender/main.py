"""
WhatsApp Sender — microservicio que envía mensajes salientes a WhatsApp
Business Cloud API (Meta).

Endpoint principal:
    POST /send-message
    {
      "to":   "51977972106",
      "type": "text",
      "text": {"body": "Hola, tu matrícula está confirmada."}
    }

También acepta type="template" con la estructura estándar de Meta.
"""

import os
import logging
import httpx

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Any

logger = logging.getLogger("whatsapp-sender")
logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(message)s")

WHATSAPP_TOKEN          = os.getenv("WHATSAPP_TOKEN", "")
WHATSAPP_PHONE_NUMBER_ID = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "")
WHATSAPP_API_VERSION    = os.getenv("WHATSAPP_API_VERSION", "v18.0")
WHATSAPP_API_URL        = os.getenv("WHATSAPP_API_URL",
                                    f"https://graph.facebook.com/{WHATSAPP_API_VERSION}/{WHATSAPP_PHONE_NUMBER_ID}/messages")
SENDER_PORT             = int(os.getenv("SYSTEM_WHATSAPP_SENDER_PORT", 8001))


app = FastAPI(title="WhatsApp Sender — Centro de Idiomas")


class SendMessageRequest(BaseModel):
    to: str
    type: str = "text"
    text: dict[str, Any] | None = None
    template: dict[str, Any] | None = None


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "token_set":   bool(WHATSAPP_TOKEN),
        "phone_id_set": bool(WHATSAPP_PHONE_NUMBER_ID),
    }


@app.post("/send-message")
async def send_message(body: SendMessageRequest):
    if not WHATSAPP_TOKEN or not WHATSAPP_PHONE_NUMBER_ID:
        logger.error("[SEND] Faltan WHATSAPP_TOKEN o WHATSAPP_PHONE_NUMBER_ID")
        raise HTTPException(status_code=500,
                            detail="Credenciales de WhatsApp no configuradas")

    payload: dict[str, Any] = {
        "messaging_product": "whatsapp",
        "to":   body.to,
        "type": body.type,
    }
    if body.type == "text":
        payload["text"] = body.text or {"body": ""}
    elif body.type == "template":
        payload["template"] = body.template or {}
    else:
        payload[body.type] = getattr(body, body.type, None)

    headers = {
        "Authorization": f"Bearer {WHATSAPP_TOKEN}",
        "Content-Type":  "application/json",
    }

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(WHATSAPP_API_URL, json=payload, headers=headers)
        if resp.status_code >= 400:
            logger.error("[SEND] Meta %s: %s", resp.status_code, resp.text[:400])
            raise HTTPException(status_code=resp.status_code, detail=resp.text)
        return resp.json()
    except httpx.HTTPError as e:
        logger.exception("[SEND] HTTP error: %s", e)
        raise HTTPException(status_code=502, detail=str(e))


@app.get("/")
async def root():
    return {"service": "whatsapp-sender", "port": SENDER_PORT}

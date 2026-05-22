"""
MCP Server McpMessenger
Envía mensajes y links de pago vía WhatsApp llamando al microservicio whatsapp-sender.
"""

import os
import logging
import httpx

logger = logging.getLogger(__name__)

WHATSAPP_SENDER_URL = os.getenv("SYSTEM_WHATSAPP_SENDER_URL", "http://whatsapp-sender:8001")


class McpMessenger:
    def __init__(self):
        pass

    def send_message(self, recipient_id, message):
        """Envía mensaje de texto al usuario."""
        try:
            with httpx.Client(timeout=10.0) as client:
                resp = client.post(
                    f"{WHATSAPP_SENDER_URL}/send-message",
                    json={
                        "to":   recipient_id,
                        "type": "text",
                        "text": {"body": message},
                    },
                )
            if resp.status_code == 200:
                logger.info(f"[MCP MESSENGER] Mensaje enviado a {recipient_id}")
                return True
            logger.error(f"[MCP MESSENGER] sender devolvió {resp.status_code}: {resp.text}")
            return False
        except Exception as e:
            logger.error(f"[MCP MESSENGER] Error enviando a {recipient_id}: {e}")
            return False

    def send_template_message(self, recipient_id, template_name, template_params,
                              language_code="es_PE"):
        try:
            payload = {
                "to":   recipient_id,
                "type": "template",
                "template": {
                    "name":     template_name,
                    "language": {"code": language_code},
                    "components": [
                        {"type": "body",
                         "parameters": [{"type": "text", "text": p} for p in (template_params or [])]}
                    ],
                },
            }
            with httpx.Client(timeout=10.0) as client:
                resp = client.post(f"{WHATSAPP_SENDER_URL}/send-message", json=payload)
            return resp.status_code == 200
        except Exception as e:
            logger.error(f"[MCP MESSENGER] Error template {template_name}: {e}")
            return False

    def send_payment_link(self, recipient_id, payment_link, reference):
        msg = (f"💳 Enlace de pago de tu matrícula ({reference}):\n{payment_link}\n\n"
               "Una vez completes el pago, tu matrícula quedará confirmada automáticamente.")
        return self.send_message(recipient_id, msg)

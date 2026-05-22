"""
MCP Server McpPayments
Genera links MercadoPago, verifica estado y registra pagos vía system_payment.
"""

import logging
import httpx
import os
from datetime import datetime

logger = logging.getLogger(__name__)

SYSTEM_PAYMENT_URL = os.getenv("SYSTEM_PAYMENT_URL", "http://payment-system:8003")
MP_API_URL = "https://api.mercadopago.com/v1"


class McpPayments:
    def __init__(self):
        pass

    def _sp(self, method: str, path: str, **kwargs) -> dict:
        url = f"{SYSTEM_PAYMENT_URL}{path}"
        try:
            with httpx.Client(timeout=15.0) as client:
                resp = getattr(client, method)(url, **kwargs)
            if resp.status_code >= 400:
                logger.error(f"system_payment {method} {path} -> {resp.status_code} {resp.text}")
                raise RuntimeError(f"system_payment error {resp.status_code}: {resp.text}")
            return resp.json()
        except Exception as e:
            logger.error(f"Error llamando a system_payment {method} {path}: {e}")
            raise

    def generate_payment_link(self, amount: float, reference: str, user_id: str = None) -> dict:
        """
        Crea una preferencia de pago en MercadoPago.
        Llama a POST /generate-link de system_payment.
        Devuelve {link, preference_id, amount, currency, external_reference}.
        Se agrega la fecha actual al final de la referencia (ej: WA_51918674173_2026-05-21).
        """
        now_date = datetime.now().strftime("%Y-%m-%d")
        external_ref = f"{reference}_{now_date}" if not reference.startswith("MAT_") else reference

        payload = {
            "external_reference": external_ref,
            "amount": amount,
            "currency": "PEN",
            "description": f"Matrícula Centro de Idiomas — {reference}",
        }
        if user_id:
            payload["payer_email"] = f"{user_id}@placeholder.local"

        result = self._sp("post", "/generate-link", json=payload)
        logger.info(f"generate_payment_link OK — ref={external_ref}")
        return result

    def verify_payment(self, payment_id: str) -> dict:
        """Consulta directa a MercadoPago por payment_id."""
        url = f"{MP_API_URL}/payments/{payment_id}"
        try:
            with httpx.Client(timeout=10.0) as client:
                resp = client.get(url)
            if resp.status_code != 200:
                logger.warning(f"MP verify {payment_id} -> {resp.status_code}")
                return {"status": "unknown", "payment_id": payment_id}
        except Exception as e:
            logger.error(f"Error consultando MP payment {payment_id}: {e}")
            return {"status": "error", "payment_id": payment_id, "error": str(e)}

        data = resp.json()
        return {
            "status":            data.get("status"),
            "payment_id":        payment_id,
            "amount":            data.get("transaction_amount"),
            "currency":          data.get("currency_id"),
            "date_approved":     data.get("date_approved"),
            "date_created":      data.get("date_created"),
            "payment_method":    data.get("payment_method_id"),
            "payer_email":       data.get("payer", {}).get("email"),
            "external_reference":data.get("external_reference"),
        }

    def get_payment_status(self, external_reference: str) -> dict:
        """Estado de pago consultando system_payment por external_reference."""
        result = self._sp("get", f"/payment-status/{external_reference}")
        logger.info(f"get_payment_status OK — ref={external_reference} status={result.get('status')}")
        return result

    def record_payment(self, payment_data: dict) -> bool:
        """En arquitectura actual, system_payment registra automáticamente."""
        logger.info(f"record_payment llamado — {payment_data.get('payment_id','?')}")
        return True

    def refund_payment(self, payment_id: str, amount: float = None) -> dict:
        """Reembolso vía MercadoPago."""
        url = f"{MP_API_URL}/payments/{payment_id}/refunds"
        payload = {}
        if amount is not None:
            payload["amount"] = amount
        try:
            with httpx.Client(timeout=15.0) as client:
                resp = client.post(url, json=payload)
            return resp.json() if resp.status_code in (200, 201) else {
                "error": resp.text, "status": resp.status_code,
            }
        except Exception as e:
            logger.error(f"Error reembolsando {payment_id}: {e}")
            return {"error": str(e), "payment_id": payment_id}

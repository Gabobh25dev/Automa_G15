"""
AI Agent PaymentAgent — genera y verifica pagos de matrículas vía MercadoPago.
"""

from prompts.customer_service.agents import PROMPT_PAYMENT  # noqa: F401


class PaymentAgent:
    ROLE = PROMPT_PAYMENT

    def __init__(self, mcp_servers):
        self.mcp_servers     = mcp_servers
        self.payments_server = mcp_servers.get("payments")

    def generate_payment_link(self, amount, reference, user_id=None):
        """Genera un link de pago MercadoPago. Reference suele ser MAT_<id> o WA_<telefono>."""
        if not self.payments_server:
            return {"ok": False, "error": "Servicio de pagos no disponible"}
        try:
            return self.payments_server.generate_payment_link(amount, reference, user_id)
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def verify_payment(self, payment_id):
        if not self.payments_server:
            return {"status": "error", "message": "Servicio de pagos no disponible"}
        return self.payments_server.verify_payment(payment_id)

    def get_payment_status(self, external_reference):
        if not self.payments_server:
            return {"status": "error", "message": "Servicio de pagos no disponible"}
        return self.payments_server.get_payment_status(external_reference)

    def record_payment(self, payment_data):
        if not self.payments_server:
            return False
        return self.payments_server.record_payment(payment_data)

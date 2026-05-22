"""
MCP Server McpWhatsapp
Consulta información de contacto e historial de WhatsApp.
"""


class McpWhatsapp:
    def __init__(self):
        pass

    def get_contact_info(self, sender_id):
        """
        Devuelve info básica de contacto. En producción se enriquece consultando
        la WhatsApp Business API (perfil del contacto).
        """
        return {
            "name":        f"Estudiante {sender_id[-4:]}" if sender_id and len(sender_id) >= 4 else "Estudiante",
            "profile_pic": None,
            "status":      "disponible",
            "verified":    False,
        }

    def get_message_history(self, sender_id, limit=50):
        """En esta versión devolvemos vacío — el historial real vive en Redis."""
        return []

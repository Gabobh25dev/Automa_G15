"""
AI Agent IdentifierAgent — identifica al estudiante remitente y construye su contexto.
"""

from prompts.customer_service.agents import PROMPT_IDENTIFIER  # noqa: F401


class IdentifierAgent:
    ROLE = PROMPT_IDENTIFIER

    def __init__(self, mcp_servers):
        self.mcp_servers     = mcp_servers
        self.whatsapp_server = mcp_servers.get("whatsapp")
        self.database_server = mcp_servers.get("database")

    def identify(self, sender_id):
        contact_info = {}
        if self.whatsapp_server:
            contact_info = self.whatsapp_server.get_contact_info(sender_id)

        user_profile = {}
        if self.database_server:
            user_profile = self.database_server.get_or_create_user_profile(sender_id, contact_info)

        return {
            "user_id":      sender_id,
            "is_admin":     user_profile.get("is_admin", False),
            "name":         contact_info.get("name", user_profile.get("name", "Estudiante")),
            "phone_number": sender_id,
            "profile":      user_profile,
            "contact_info": contact_info,
        }

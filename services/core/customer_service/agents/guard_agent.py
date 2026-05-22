"""
AI Agent GuardAgent — primera línea de seguridad del servicio al estudiante.
"""

import logging

from prompts.customer_service.agents import PROMPT_GUARD  # noqa: F401

logger = logging.getLogger(__name__)


class GuardAgent:
    ROLE = PROMPT_GUARD

    def __init__(self, mcp_servers):
        self.mcp_servers = mcp_servers
        self.security_server = mcp_servers.get("security")

    def validate_message(self, message, sender_id):
        if not self.security_server:
            return True
        is_valid   = self.security_server.validate_message_content(message, sender_id)
        is_blocked = self.security_server.is_sender_blocked(sender_id)
        return is_valid and not is_blocked

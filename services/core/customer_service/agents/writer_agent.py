"""
AI Agent WriterAgent — redacta el mensaje final para WhatsApp.
"""

import logging

from prompts.customer_service.agents import PROMPT_WRITER  # noqa: F401

logger = logging.getLogger(__name__)


class WriterAgent:
    ROLE = PROMPT_WRITER
    MAX_LEN = 4096  # límite de WhatsApp

    def __init__(self, mcp_servers):
        self.mcp_servers      = mcp_servers
        self.messenger_server = mcp_servers.get("messenger")

    def redact_message(self, message):
        formatted = (message or "").strip()
        if len(formatted) > self.MAX_LEN:
            formatted = formatted[: self.MAX_LEN - 4] + "..."
        return formatted

    def send_message(self, recipient_id, message):
        if not self.messenger_server:
            logger.error("McpMessenger no disponible")
            return False
        return self.messenger_server.send_message(recipient_id, self.redact_message(message))

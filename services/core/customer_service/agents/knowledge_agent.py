"""
AI Agent KnowledgeAgent — consulta el RAG (políticas, descuentos, niveles, etc).
"""

from prompts.customer_service.agents import PROMPT_KNOWLEDGE  # noqa: F401


class KnowledgeAgent:
    ROLE = PROMPT_KNOWLEDGE

    def __init__(self, mcp_servers):
        self.mcp_servers = mcp_servers
        self.rag_server  = mcp_servers.get("rag")

    def query_knowledge(self, topic, user_id=None):
        if not self.rag_server:
            return "Lo siento, no puedo acceder a la base de conocimiento en este momento."

        results = self.rag_server.search(topic, limit=3)
        if not results:
            return f"No encontré información específica sobre '{topic}'. Te sugiero contactar a recepción."

        response = f"Información sobre '{topic}':\n\n"
        for i, r in enumerate(results, 1):
            content = (r.get("content") or "").strip()
            response += f"{i}. {content[:220]}\n"
        return response

    def add_policy(self, content, metadata=None):
        if not self.rag_server:
            return None
        return self.rag_server.add_document(content, metadata or {})

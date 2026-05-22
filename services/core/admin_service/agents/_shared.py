"""
Agentes del servicio Administrativo.
Reutilizan la implementación del customer_service pero cargan los prompts ADMIN.
La lógica de permisos elevados está concentrada en mcp_security
(que retorna True automáticamente para admins) y en core_auth_settings.
"""

from prompts.admin_service.agents import (
    PROMPT_GUARD, PROMPT_IDENTIFIER, PROMPT_KNOWLEDGE, PROMPT_NEXUS,
    PROMPT_PAYMENT, PROMPT_QUERY, PROMPT_WRITER,
)

from customer_service.agents.guard_agent      import GuardAgent      as _BaseGuard
from customer_service.agents.identifier_agent import IdentifierAgent as _BaseIdentifier
from customer_service.agents.knowledge_agent  import KnowledgeAgent  as _BaseKnowledge
from customer_service.agents.payment_agent    import PaymentAgent    as _BasePayment
from customer_service.agents.query_agent      import QueryAgent      as _BaseQuery
from customer_service.agents.writer_agent     import WriterAgent     as _BaseWriter


class GuardAgent(_BaseGuard):
    ROLE = PROMPT_GUARD


class IdentifierAgent(_BaseIdentifier):
    ROLE = PROMPT_IDENTIFIER

    def identify(self, sender_id):
        ctx = super().identify(sender_id)
        # En servicio admin, marcamos is_admin=True a priori.
        ctx["is_admin"] = True
        return ctx


class KnowledgeAgent(_BaseKnowledge):
    ROLE = PROMPT_KNOWLEDGE


class PaymentAgent(_BasePayment):
    ROLE = PROMPT_PAYMENT


class QueryAgent(_BaseQuery):
    ROLE = PROMPT_QUERY


class WriterAgent(_BaseWriter):
    ROLE = PROMPT_WRITER

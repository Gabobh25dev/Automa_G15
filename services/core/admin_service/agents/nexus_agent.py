"""
AI Agent NexusAgent (admin) — orquestador del servicio Administrativo.
Permite operaciones de gestión que no están disponibles en el flujo del estudiante.
"""

import logging

from prompts.admin_service.agents import PROMPT_NEXUS  # noqa: F401

from .identifier_agent import IdentifierAgent
from .query_agent      import QueryAgent
from .knowledge_agent  import KnowledgeAgent
from .writer_agent     import WriterAgent
from .guard_agent      import GuardAgent
from .payment_agent    import PaymentAgent

logger = logging.getLogger(__name__)


class NexusAgent:
    ROLE = PROMPT_NEXUS

    def __init__(self, mcp_servers):
        self.mcp_servers      = mcp_servers
        self.identifier_agent = IdentifierAgent(mcp_servers)
        self.query_agent      = QueryAgent(mcp_servers)
        self.knowledge_agent  = KnowledgeAgent(mcp_servers)
        self.writer_agent     = WriterAgent(mcp_servers)
        self.guard_agent      = GuardAgent(mcp_servers)
        self.payment_agent    = PaymentAgent(mcp_servers)

    # ── Orquestación admin ───────────────────────────────────────────────

    def process_request(self, message, sender_id):
        if not self.guard_agent.validate_message(message, sender_id):
            return "Operación bloqueada por seguridad."

        ctx = self.identifier_agent.identify(sender_id)
        intent = self._intent(message)

        if intent == "reporte_matriculas":
            return self._reporte_matriculas()
        if intent == "reporte_ingresos":
            return self._reporte_ingresos()
        if intent == "secciones_abiertas":
            return self._secciones_abiertas()
        if intent == "confirmar_matricula":
            return self._confirmar_matricula(message)
        if intent == "cancelar_matricula":
            return self._cancelar_matricula(message)
        if intent == "ayuda":
            return self._ayuda_admin()

        return self.writer_agent.redact_message(
            "Hola admin 👋. Comandos disponibles:\n"
            "• `reporte matriculas`     — matrículas por estado\n"
            "• `reporte ingresos`       — ingresos por mes\n"
            "• `secciones abiertas`     — listado con cupos\n"
            "• `confirmar matricula <id>` — pasa una matrícula a CONFIRMADA\n"
            "• `cancelar matricula <id>`  — pasa una matrícula a CANCELADA\n"
            "• `ayuda`                  — ver este menú"
        )

    def _intent(self, msg: str) -> str:
        m = (msg or "").lower()
        if "ayuda" in m:                                 return "ayuda"
        if "reporte" in m and "matricula" in m:           return "reporte_matriculas"
        if "reporte" in m and "ingreso" in m:             return "reporte_ingresos"
        if "secciones" in m and "abiert" in m:            return "secciones_abiertas"
        if "confirmar" in m and "matricula" in m:         return "confirmar_matricula"
        if "cancelar" in m and "matricula" in m:          return "cancelar_matricula"
        return "otro"

    # ── Handlers ─────────────────────────────────────────────────────────

    def _reporte_matriculas(self):
        db = self.mcp_servers.get("database")
        if not db:
            return self.writer_agent.redact_message("DB no disponible.")
        r = db.execute_sql(
            "SELECT em.nombre AS estado, COUNT(*) AS total "
            "FROM enrollments e JOIN estado_matricula em ON e.id_estado = em.id "
            "GROUP BY em.nombre ORDER BY total DESC"
        )
        if not r.get("ok"):
            return self.writer_agent.redact_message(f"Error: {r.get('error')}")
        rows = r.get("rows", [])
        if not rows:
            return self.writer_agent.redact_message("No hay matrículas registradas todavía.")
        lines = ["📊 *Matrículas por estado:*"]
        total = 0
        for row in rows:
            lines.append(f"• {row['estado']}: {row['total']}")
            total += int(row["total"])
        lines.append(f"\n*Total general:* {total}")
        return self.writer_agent.redact_message("\n".join(lines))

    def _reporte_ingresos(self):
        db = self.mcp_servers.get("database")
        if not db:
            return self.writer_agent.redact_message("DB no disponible.")
        r = db.execute_sql(
            "SELECT to_char(date_trunc('month', e.created_at), 'YYYY-MM') AS mes, "
            "       COUNT(*) AS matriculas, "
            "       SUM(e.monto_total - e.descuento) AS ingreso "
            "FROM enrollments e "
            "JOIN estado_matricula em ON e.id_estado = em.id "
            "WHERE em.codigo IN ('CONFIRMADA','EN_CURSO','COMPLETADA') "
            "GROUP BY 1 ORDER BY 1 DESC LIMIT 6"
        )
        if not r.get("ok"):
            return self.writer_agent.redact_message(f"Error: {r.get('error')}")
        rows = r.get("rows", [])
        if not rows:
            return self.writer_agent.redact_message("Aún no hay ingresos registrados.")
        lines = ["💰 *Ingresos últimos 6 meses:*"]
        for row in rows:
            ing = float(row["ingreso"]) if row["ingreso"] is not None else 0.0
            lines.append(f"• {row['mes']}: {row['matriculas']} matrículas — S/. {ing:,.2f}")
        return self.writer_agent.redact_message("\n".join(lines))

    def _secciones_abiertas(self):
        db = self.mcp_servers.get("database")
        if not db:
            return self.writer_agent.redact_message("DB no disponible.")
        result = db.query_open_sections()
        rows = result.get("rows", []) if isinstance(result, dict) else []
        if not rows:
            return self.writer_agent.redact_message("No hay secciones abiertas actualmente.")
        lines = ["📚 *Secciones abiertas:*"]
        for row in rows[:20]:
            lines.append(f"• {row['codigo']} | {row['idioma']} {row['nivel_codigo']} | "
                         f"{row['modalidad']} | cupos {row['cupos_disponibles']}/{row['cupo_maximo']}")
        return self.writer_agent.redact_message("\n".join(lines))

    def _confirmar_matricula(self, msg):
        import re
        match = re.search(r"\b(\d+)\b", msg)
        if not match:
            return self.writer_agent.redact_message(
                "Indica el ID de la matrícula. Ej: `confirmar matricula 42`."
            )
        eid = int(match.group(1))
        db = self.mcp_servers.get("database")
        r = db.confirm_enrollment(eid)
        if r.get("success") and r.get("rows_affected", 0) > 0:
            return self.writer_agent.redact_message(f"✅ Matrícula #{eid} confirmada.")
        return self.writer_agent.redact_message(
            f"No se pudo confirmar la matrícula #{eid}. Detalle: {r.get('error') or 'ya no está PENDIENTE'}."
        )

    def _cancelar_matricula(self, msg):
        import re
        match = re.search(r"\b(\d+)\b", msg)
        if not match:
            return self.writer_agent.redact_message(
                "Indica el ID. Ej: `cancelar matricula 42`."
            )
        eid = int(match.group(1))
        db = self.mcp_servers.get("database")
        r = db.execute_dml(
            "UPDATE enrollments "
            "SET id_estado = (SELECT id FROM estado_matricula WHERE codigo='CANCELADA') "
            "WHERE id = $1",
            [eid],
        )
        if r.get("success") and r.get("rows_affected", 0) > 0:
            return self.writer_agent.redact_message(f"🛑 Matrícula #{eid} cancelada.")
        return self.writer_agent.redact_message(f"No se pudo cancelar #{eid}.")

    def _ayuda_admin(self):
        return self.writer_agent.redact_message(
            "🛠️ *Comandos admin disponibles:*\n"
            "• `reporte matriculas`\n"
            "• `reporte ingresos`\n"
            "• `secciones abiertas`\n"
            "• `confirmar matricula <id>`\n"
            "• `cancelar matricula <id>`"
        )

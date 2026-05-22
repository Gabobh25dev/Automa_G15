"""
AI Agent QueryAgent — consultas a la DB del Centro de Idiomas.
"""

import logging

from prompts.customer_service.agents import PROMPT_QUERY  # noqa: F401
from customer_service.mcp_servers.mcp_database import get_schema_short

logger = logging.getLogger(__name__)


class QueryAgent:
    ROLE = PROMPT_QUERY

    def __init__(self, mcp_servers):
        self.mcp_servers     = mcp_servers
        self.database_server = mcp_servers.get("database")
        self._schema_summary = get_schema_short()

    def get_schema_context(self) -> str:
        return self._schema_summary

    # ── Consultas de dominio (matrículas) ─────────────────────────────────

    def check_open_sections(self, idioma=None, nivel=None, modalidad=None):
        """Devuelve secciones ABIERTAS con cupos disponibles."""
        if not self.database_server:
            return "Error: servidor de base de datos no disponible."
        try:
            return self.database_server.query_open_sections(idioma, nivel, modalidad)
        except Exception as exc:
            logger.warning("[QueryAgent] check_open_sections error: %s", exc)
            return "No pude consultar las secciones. Intenta de nuevo más tarde."

    def get_student_info(self, student_wa):
        """Información del estudiante por número de WhatsApp."""
        if not self.database_server:
            return None
        try:
            r = self.database_server.execute_sql(
                "SELECT s.id, s.name, s.doc_identidad, td.nombre AS tipo_doc, "
                "       s.email, s.fecha_nacimiento, s.created_at "
                "FROM students s "
                "LEFT JOIN tipo_documento td ON s.id_tipo_documento = td.id "
                "WHERE s.whatsapp_number = $1",
                [str(student_wa)],
            )
            if r.get("ok") and r["rows"]:
                return r["rows"][0]
            return None
        except Exception as exc:
            logger.warning("[QueryAgent] get_student_info error: %s", exc)
            return None

    def get_active_enrollment(self, student_wa):
        """Devuelve la matrícula activa (PENDIENTE/CONFIRMADA/EN_CURSO) del estudiante."""
        if not self.database_server:
            return None
        try:
            r = self.database_server.get_active_enrollment(student_wa)
            if r.get("ok") and r["rows"]:
                return r["rows"][0]
            return None
        except Exception as exc:
            logger.warning("[QueryAgent] get_active_enrollment error: %s", exc)
            return None

    def get_section_by_code(self, codigo_seccion):
        """Detalle completo de una sección por su código (p.ej. ENG-A1-2026-1-MAR)."""
        if not self.database_server:
            return None
        try:
            r = self.database_server.execute_sql(
                "SELECT s.id, s.codigo, c.id AS course_id, c.precio_base, "
                "       c.nombre AS curso, i.nombre AS idioma, n.nombre AS nivel, "
                "       m.codigo AS modalidad, s.horario, "
                "       s.fecha_inicio, s.fecha_fin, "
                "       s.cupo_maximo, s.cupo_actual, "
                "       (s.cupo_maximo - s.cupo_actual) AS cupos_disponibles, "
                "       es.codigo AS estado "
                "FROM sections s "
                "JOIN courses    c  ON s.id_curso     = c.id "
                "JOIN idioma     i  ON c.id_idioma    = i.id "
                "JOIN nivel      n  ON c.id_nivel     = n.id "
                "JOIN modalidad  m  ON s.id_modalidad = m.id "
                "JOIN estado_seccion es ON s.id_estado = es.id "
                "WHERE s.codigo = $1",
                [str(codigo_seccion)],
            )
            if r.get("ok") and r["rows"]:
                return r["rows"][0]
            return None
        except Exception as exc:
            logger.warning("[QueryAgent] get_section_by_code error: %s", exc)
            return None

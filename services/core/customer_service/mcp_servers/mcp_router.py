"""
MCP Server McpRouter (servicio al estudiante).
Enruta entre agentes y orquesta. Expone herramientas MCP de DB
(lectura/escritura) sin hardcodear estructura de tablas en el prompt.
"""

import asyncpg
import os
import re
import asyncio
import logging as _log

from .mcp_datetime import McpDateTime, get_current_datetime  # noqa: F401
from .mcp_database import McpDatabase  # noqa: F401

_logger = _log.getLogger(__name__)

_DB_CENTRO = {
    "host":     os.getenv("DB_CENTRO_HOST"),
    "port":     int(os.getenv("DB_CENTRO_PORT", 5432)),
    "user":     os.getenv("DB_CENTRO_USER"),
    "password": os.getenv("DB_CENTRO_PASSWORD"),
    "database": os.getenv("DB_CENTRO_NAME"),
}
_DSN_CENTRO = "postgresql://{user}:{password}@{host}:{port}/{database}".format(**_DB_CENTRO)


async def _ejecutar_sql(query: str, params: list | None = None) -> dict:
    try:
        conn = await asyncpg.connect(_DSN_CENTRO, timeout=15)
        try:
            rows = await conn.fetch(query, *(params or []))
            if rows:
                cols = list(rows[0].keys())
                data = [dict(r) for r in rows]
            else:
                cols, data = [], []
            return {"ok": True, "columns": cols, "rows": data, "count": len(data)}
        except Exception as exc:
            _logger.warning("[McpRouter:execute_sql] error: %s", exc)
            return {"ok": False, "error": str(exc), "columns": [], "rows": [], "count": 0}
        finally:
            await conn.close()
    except Exception as exc:
        return {"ok": False, "error": f"No se pudo conectar a DB: {exc}",
                "columns": [], "rows": [], "count": 0}


def execute_sql(query: str, params: list | None = None) -> dict:
    """
    Ejecuta consultas SQL de LECTURA (SELECT / SHOW / WITH / EXPLAIN).
    BLOQUEA DML/DDL.
    """
    q = (query or "").strip()
    if re.match(r"^(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|TRUNCATE|GRANT|REVOKE)\b",
                q, re.IGNORECASE):
        return {"ok": False, "error": "Solo se permiten consultas de lectura (SELECT/SHOW/WITH).",
                "columns": [], "rows": [], "count": 0}
    if not q.upper().startswith(("SELECT", "SHOW", "WITH", "EXPLAIN")):
        return {"ok": False, "error": "Solo se permiten consultas de lectura (SELECT/SHOW/WITH).",
                "columns": [], "rows": [], "count": 0}

    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(_ejecutar_sql(q, params))
    finally:
        loop.close()


async def _ejecutar_dml(query: str, params: list | None = None, cmd: str = "") -> dict:
    try:
        conn = await asyncpg.connect(_DSN_CENTRO, timeout=15)
        try:
            if cmd == "INSERT":
                if "returning" not in query.lower():
                    query = f"{query.rstrip(';')} RETURNING *"
                row = await conn.fetchrow(query, *(params or []))
                last_id = row[0] if row else None
                return {"success": True,
                        "message": f"Registro insertado. ID: {last_id}",
                        "rows_affected": 1, "last_insert_id": last_id, "error": None}
            elif cmd:
                status = await conn.execute(query, *(params or []))
                m = re.match(r"\w+\s+(\d+)", status or "")
                affected = int(m.group(1)) if m else 0
                return {"success": True,
                        "message": f"{cmd.lower()} ejecutado. Filas afectadas: {affected}",
                        "rows_affected": affected, "last_insert_id": None, "error": None}
        except Exception as exc:
            _logger.warning("[McpRouter:execute_dml] error: %s", exc)
            return {"success": False, "error": str(exc),
                    "rows_affected": 0, "last_insert_id": None}
        finally:
            await conn.close()
    except Exception as exc:
        return {"success": False, "error": f"No se pudo conectar a DB: {exc}",
                "rows_affected": 0, "last_insert_id": None}


def execute_dml(query: str, params: list | None = None) -> dict:
    """
    Ejecuta operaciones de ESCRITURA (INSERT / UPDATE / DELETE).
    BLOQUEA DDL.
    """
    q = (query or "").strip()
    cmd = (q.split()[0].upper() if q.split() else "")
    if cmd in ("DROP", "ALTER", "CREATE", "TRUNCATE", "GRANT", "REVOKE"):
        return {"success": False, "error": f"Operación DDL '{cmd}' no permitida.", "rows_affected": 0}
    if cmd not in ("SELECT", "INSERT", "UPDATE", "DELETE"):
        return {"success": False, "error": f"Solo SELECT/INSERT/UPDATE/DELETE. Recibido: '{cmd}'",
                "rows_affected": 0}
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(_ejecutar_dml(q, params, cmd))
    finally:
        loop.close()


# ── Catálogo de herramientas MCP (para insertar en el prompt del LLM) ─────────

MCP_TOOLS = [
    {"name": "get_db_schema",        "servicio": "mcp_database",
     "description": "Estructura COMPLETA de la BD del centro (tablas, columnas, tipos, FKs).",
     "args": {}},
    {"name": "get_schema_summary",   "servicio": "mcp_database",
     "description": "Resumen legible del esquema, apto para LLM.",
     "args": {"fmt": "'text' o 'json' (opcional)"}},
    {"name": "describe_table",       "servicio": "mcp_database",
     "description": "Estructura detallada de una tabla.",
     "args": {"table": "p.ej. students, courses, sections, enrollments"}},
    {"name": "validate_column",      "servicio": "mcp_database",
     "description": "Verifica que una columna exista.",
     "args": {"table": "tabla", "column": "columna"}},
    {"name": "execute_sql",          "servicio": "mcp_database",
     "description": "SELECT/SHOW/WITH sobre la BD del centro.",
     "args": {"query": "SQL de lectura", "params": "lista de parámetros (opcional)"}},
    {"name": "execute_dml",          "servicio": "mcp_database",
     "description": "INSERT/UPDATE/DELETE sobre la BD del centro. BLOQUEA DDL.",
     "args": {"query": "SQL de escritura", "params": "lista de parámetros (opcional)"}},
    {"name": "get_current_datetime", "servicio": "datetime",
     "description": "Fecha y hora actual en Perú (UTC-5).",
     "args": {"format": "'iso','pretty','date','time','datetime'"}},
    {"name": "get_current_date",     "servicio": "datetime",
     "description": "Fecha actual (YYYY-MM-DD).", "args": {}},
    {"name": "get_current_time",     "servicio": "datetime",
     "description": "Hora actual (HH:MM:SS, UTC-5).", "args": {}},
    {"name": "get_day_of_week",      "servicio": "datetime",
     "description": "Día de la semana actual en español.", "args": {}},
    {"name": "is_today_holiday",     "servicio": "datetime",
     "description": "Indica si hoy es feriado.", "args": {"country": "'PE' por defecto"}},
]


class McpRouter:
    def __init__(self):
        self.datetime = McpDateTime()
        self.database = McpDatabase()

    def list_tools(self):
        return MCP_TOOLS

    def route_message(self, message, sender_id, intent, entities):
        return {"message": message, "sender_id": sender_id,
                "intent": intent, "entities": entities,
                "routed_to": f"handler_for_{intent}"}

    def orchestrate_flow(self, flow_steps):
        return [{"step": s, "status": "processed"} for s in flow_steps]

"""
MCP Server McpDatabase — acceso cognitivo a la base de datos del Centro de Idiomas.
Lee el esquema desde information_schema de la BD en tiempo real.
Expone herramientas de lectura/escritura para que el LLM las use sin
hardcodear nombres de tablas ni columnas en el prompt.
"""

import json
import logging
import asyncpg
import os
import asyncio

logger = logging.getLogger(__name__)

_DB_CENTRO = {
    "host":     os.getenv("DB_CENTRO_HOST"),
    "port":     int(os.getenv("DB_CENTRO_PORT", 5432)),
    "user":     os.getenv("DB_CENTRO_USER"),
    "password": os.getenv("DB_CENTRO_PASSWORD"),
    "database": os.getenv("DB_CENTRO_NAME"),
}
_DSN_CENTRO = "postgresql://{user}:{password}@{host}:{port}/{database}".format(**_DB_CENTRO)


async def _fetch_schema() -> dict:
    """Lee el esquema completo desde information_schema."""
    try:
        conn = await asyncpg.connect(_DSN_CENTRO, timeout=15)
        try:
            rows = await conn.fetch("""
                SELECT table_name, column_name, data_type, is_nullable,
                       column_default
                FROM information_schema.columns
                WHERE table_schema = 'public'
                ORDER BY table_name, ordinal_position
            """)
            fk_rows = await conn.fetch("""
                SELECT tc.table_name, kcu.column_name,
                       ccu.table_name AS foreign_table,
                       ccu.column_name AS foreign_column
                FROM information_schema.table_constraints AS tc
                JOIN information_schema.key_column_usage AS kcu
                    ON tc.constraint_name = kcu.constraint_name
                JOIN information_schema.constraint_column_usage AS ccu
                    ON ccu.constraint_name = tc.constraint_name
                WHERE tc.constraint_type = 'FOREIGN KEY'
                  AND tc.table_schema = 'public'
                ORDER BY tc.table_name, kcu.column_name
            """)
            tables: dict = {}
            for r in rows:
                tn = r["table_name"]
                col = {
                    "name":     r["column_name"],
                    "type":     r["data_type"],
                    "nullable": r["is_nullable"] == "YES",
                    "default":  r.get("column_default"),
                }
                tables.setdefault(tn, {"columns": [], "constraints": []})
                tables[tn]["columns"].append(col)

            for fk in fk_rows:
                tn = fk["table_name"]
                tables.setdefault(tn, {"columns": [], "constraints": []})
                tables[tn]["constraints"].append({
                    "column":         fk["column_name"],
                    "foreign_table":  fk["foreign_table"],
                    "foreign_column": fk["foreign_column"],
                })
            return tables
        finally:
            await conn.close()
    except Exception as exc:
        logger.warning("[McpDatabase] Error leyendo information_schema: %s", exc)
        return {}


def _schema_to_summary(schema: dict) -> str:
    lines = ["ESTRUCTURA DE LA BASE DE DATOS DEL CENTRO DE IDIOMAS (leída desde la BD en vivo):\n"]
    for tn in sorted(schema):
        lines.append(f"  Tabla: {tn}")
        for col in schema[tn]["columns"]:
            null_str = "NULL" if col["nullable"] else "NOT NULL"
            lines.append(f"    {col['name']}: {col['type']} ({null_str})")
        for cons in schema[tn]["constraints"]:
            lines.append(f"    [FK] {cons['column']} -> {cons['foreign_table']}.{cons['foreign_column']}")
    return "\n".join(lines)


# ── Cache ────────────────────────────────────────────────────────────────────
_schema_cache: dict | None = None


def _load_schema() -> dict:
    global _schema_cache
    if _schema_cache is not None:
        return _schema_cache
    loop = asyncio.new_event_loop()
    try:
        _schema_cache = loop.run_until_complete(_fetch_schema())
    finally:
        loop.close()
    return _schema_cache or {}


def get_db_schema() -> dict:
    return _load_schema()


def get_schema_short() -> str:
    return _schema_to_summary(_load_schema())


# ── Clase MCP ────────────────────────────────────────────────────────────────

class McpDatabase:
    """Servidor MCP de la DB del Centro de Idiomas."""

    def __init__(self):
        self._schema = _load_schema()

    # ── Esquema ─────────────────────────────────────────────────────────────

    def get_db_schema(self) -> dict:
        return self._schema

    def get_schema_summary(self, fmt: str = "text") -> dict:
        if fmt == "json":
            return {"result": json.dumps(self._schema, indent=2, ensure_ascii=False)}
        return {"result": _schema_to_summary(self._schema)}

    def describe_table(self, table: str) -> dict:
        t = (table or "").strip().lower()
        tbl = self._schema.get(t)
        if not tbl:
            available = sorted(self._schema.keys())
            return {"result": f"La tabla '{table}' no existe. Tablas disponibles: {available}"}
        return {"result": {"table": t, "columns": tbl["columns"], "constraints": tbl["constraints"]}}

    def validate_column(self, table: str, column: str) -> dict:
        t = (table or "").strip().lower()
        c = (column or "").strip().lower()
        tbl = self._schema.get(t)
        if not tbl:
            return {"result": f"La tabla '{table}' no existe en el esquema."}
        cols = {col["name"] for col in tbl["columns"]}
        return {"result": "OK" if c in cols else f"La columna '{column}' no existe en '{table}'. Columnas: {sorted(cols)}"}

    # ── Lectura / escritura SQL ─────────────────────────────────────────────

    def execute_sql(self, query: str, params: list | None = None) -> dict:
        from .mcp_router import execute_sql as _exec_sql
        return _exec_sql(query, params)

    def execute_dml(self, query: str, params: list | None = None) -> dict:
        from .mcp_router import execute_dml as _exec_dml
        return _exec_dml(query, params)

    # ── Helpers de dominio (Centro de Idiomas) ──────────────────────────────

    def get_or_create_student(self, sender_id, contact_info=None):
        """Busca estudiante por WhatsApp. Si no existe, lo crea."""
        sender_id = str(sender_id or "").strip()
        existing = self.execute_sql(
            "SELECT id, name, doc_identidad, id_tipo_documento, email "
            "FROM students WHERE whatsapp_number = $1 LIMIT 1",
            [sender_id],
        )
        if existing.get("ok") and existing["rows"]:
            row = existing["rows"][0]
            return {
                "id":             row.get("id"),
                "name":           row.get("name"),
                "doc_identidad":  row.get("doc_identidad"),
                "tipo_documento": row.get("id_tipo_documento"),
                "email":          row.get("email"),
                "is_new":         False,
            }
        name = (contact_info or {}).get("name", "Invitado")
        created = self.execute_dml(
            "INSERT INTO students (whatsapp_number, name) VALUES ($1, $2)",
            [sender_id, name],
        )
        if created.get("success"):
            return {"id": created.get("last_insert_id"), "name": name, "is_new": True}
        return {"id": None, "name": name, "is_new": True, "error": created.get("error")}

    def get_or_create_user_profile(self, sender_id, contact_info=None):
        """Alias usado por IdentifierAgent — devuelve campos comunes."""
        prof = self.get_or_create_student(sender_id, contact_info)
        return {
            "id":            prof.get("id"),
            "name":          prof.get("name"),
            "doc_identidad": prof.get("doc_identidad"),
            "is_admin":      False,   # el admin se resuelve por ADMIN_PHONES en core_auth_settings
            "is_new":        prof.get("is_new", False),
        }

    def query_open_sections(self, idioma_codigo=None, nivel_codigo=None, modalidad_codigo=None):
        """
        Devuelve las secciones ABIERTAS con cupos disponibles.
        Filtra opcionalmente por idioma, nivel y modalidad.
        """
        try:
            est = self.execute_sql(
                "SELECT id FROM estado_seccion WHERE codigo = 'ABIERTA' LIMIT 1"
            )
            if not est.get("ok") or not est["rows"]:
                return {"ok": False, "error": "No se encontró el estado ABIERTA."}
            id_abierta = est["rows"][0]["id"]

            sql = (
                "SELECT s.id, s.codigo, c.nombre AS curso, "
                "       i.codigo AS idioma_codigo, i.nombre AS idioma, "
                "       n.codigo AS nivel_codigo, n.nombre AS nivel, "
                "       m.codigo AS modalidad, "
                "       s.horario, s.fecha_inicio, s.fecha_fin, "
                "       s.cupo_maximo, s.cupo_actual, "
                "       (s.cupo_maximo - s.cupo_actual) AS cupos_disponibles, "
                "       c.precio_base "
                "FROM sections s "
                "JOIN courses    c ON s.id_curso     = c.id "
                "JOIN idioma     i ON c.id_idioma    = i.id "
                "JOIN nivel      n ON c.id_nivel     = n.id "
                "JOIN modalidad  m ON s.id_modalidad = m.id "
                "WHERE s.id_estado = $1 AND s.cupo_actual < s.cupo_maximo "
            )
            params: list = [id_abierta]
            if idioma_codigo:
                sql += f" AND i.codigo = ${len(params)+1}"
                params.append(idioma_codigo.upper())
            if nivel_codigo:
                sql += f" AND n.codigo = ${len(params)+1}"
                params.append(nivel_codigo.upper())
            if modalidad_codigo:
                sql += f" AND m.codigo = ${len(params)+1}"
                params.append(modalidad_codigo.upper())
            sql += " ORDER BY i.codigo, n.orden, s.fecha_inicio"
            return self.execute_sql(sql, params)
        except Exception as exc:
            logger.warning("[McpDatabase] query_open_sections error: %s", exc)
            return {"ok": False, "error": str(exc)}

    def get_active_enrollment(self, student_wa):
        """Devuelve la matrícula activa (PENDIENTE/CONFIRMADA/EN_CURSO) del estudiante."""
        try:
            return self.execute_sql(
                "SELECT e.id, e.fecha_matricula, e.monto_total, e.descuento, "
                "       em.codigo AS estado, "
                "       s.codigo AS seccion_codigo, s.horario, "
                "       s.fecha_inicio, s.fecha_fin, "
                "       c.nombre AS curso, "
                "       i.nombre AS idioma, n.nombre AS nivel, "
                "       st.name, st.doc_identidad "
                "FROM enrollments e "
                "JOIN students st         ON e.student_id  = st.id "
                "JOIN sections s          ON e.section_id  = s.id "
                "JOIN courses  c          ON s.id_curso    = c.id "
                "JOIN idioma   i          ON c.id_idioma   = i.id "
                "JOIN nivel    n          ON c.id_nivel    = n.id "
                "JOIN estado_matricula em ON e.id_estado   = em.id "
                "WHERE st.whatsapp_number = $1 "
                "  AND em.codigo IN ('PENDIENTE','CONFIRMADA','EN_CURSO') "
                "ORDER BY e.created_at DESC LIMIT 1",
                [str(student_wa)],
            )
        except Exception as exc:
            logger.warning("[McpDatabase] get_active_enrollment error: %s", exc)
            return {"ok": False, "error": str(exc)}

    def create_enrollment(self, student_id: int, section_id: int, monto: float,
                          descuento: float = 0.0) -> dict:
        """Crea una matrícula en estado PENDIENTE."""
        try:
            return self.execute_dml(
                "INSERT INTO enrollments "
                "(student_id, section_id, id_estado, monto_total, descuento) "
                "VALUES ($1, $2, (SELECT id FROM estado_matricula WHERE codigo='PENDIENTE'), $3, $4)",
                [student_id, section_id, monto, descuento],
            )
        except Exception as exc:
            logger.warning("[McpDatabase] create_enrollment error: %s", exc)
            return {"success": False, "error": str(exc)}

    def confirm_enrollment(self, enrollment_id: int) -> dict:
        """Marca la matrícula como CONFIRMADA y incrementa el cupo_actual de la sección."""
        try:
            r1 = self.execute_dml(
                "UPDATE enrollments "
                "SET id_estado = (SELECT id FROM estado_matricula WHERE codigo='CONFIRMADA') "
                "WHERE id = $1 "
                "  AND id_estado = (SELECT id FROM estado_matricula WHERE codigo='PENDIENTE')",
                [enrollment_id],
            )
            if not r1.get("success") or r1.get("rows_affected", 0) == 0:
                return r1
            self.execute_dml(
                "UPDATE sections SET cupo_actual = cupo_actual + 1 "
                "WHERE id = (SELECT section_id FROM enrollments WHERE id = $1)",
                [enrollment_id],
            )
            return r1
        except Exception as exc:
            logger.warning("[McpDatabase] confirm_enrollment error: %s", exc)
            return {"success": False, "error": str(exc)}

    # ── Catálogos ───────────────────────────────────────────────────────────

    def list_idiomas(self):
        r = self.execute_sql("SELECT id, codigo, nombre FROM idioma WHERE activo ORDER BY id")
        return r.get("rows", []) if r.get("ok") else []

    def list_niveles(self):
        r = self.execute_sql("SELECT id, codigo, nombre, orden FROM nivel WHERE activo ORDER BY orden")
        return r.get("rows", []) if r.get("ok") else []

    def list_modalidades(self):
        r = self.execute_sql("SELECT id, codigo, nombre FROM modalidad WHERE activo ORDER BY id")
        return r.get("rows", []) if r.get("ok") else []

    def list_tipos_documento(self):
        r = self.execute_sql("SELECT id, codigo, nombre FROM tipo_documento WHERE activo ORDER BY id")
        return r.get("rows", []) if r.get("ok") else []

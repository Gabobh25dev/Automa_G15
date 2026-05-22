"""
AI Agent NexusAgent — orquestador principal del servicio al estudiante.
Coordina entre Guard, Identifier, Query, Knowledge, Payment y Writer.
"""

import logging

from prompts.customer_service.agents import PROMPT_NEXUS  # noqa: F401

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
        self.mcp_servers       = mcp_servers
        self.identifier_agent  = IdentifierAgent(mcp_servers)
        self.query_agent       = QueryAgent(mcp_servers)
        self.knowledge_agent   = KnowledgeAgent(mcp_servers)
        self.writer_agent      = WriterAgent(mcp_servers)
        self.guard_agent       = GuardAgent(mcp_servers)
        self.payment_agent     = PaymentAgent(mcp_servers)

    # ── Orquestación principal ─────────────────────────────────────────────

    def process_request(self, message, sender_id):
        # 1. Filtro de seguridad
        if not self.guard_agent.validate_message(message, sender_id):
            return "Lo siento, no puedo procesar este mensaje por razones de seguridad."

        # 2. Identificación
        ctx = self.identifier_agent.identify(sender_id)

        # 3. Clasificación de intención (regla simple basada en palabras clave)
        intent, entities = self._determine_intent_and_entities(message, ctx)

        # 4. Routing
        try:
            if intent == "consulta_oferta":
                return self._handle_oferta(entities, ctx)
            if intent == "consulta_horario":
                return self._handle_oferta(entities, ctx)
            if intent == "consulta_precio":
                return self._handle_precio(entities, ctx)
            if intent == "solicitar_matricula":
                return self._handle_matricula(entities, ctx)
            if intent == "solicitar_pago":
                return self._handle_pago(entities, ctx)
            if intent == "consultar_mi_estado":
                return self._handle_mi_estado(ctx)
            if intent == "consultar_servicios":
                return self._handle_info_query(entities, ctx)
            if intent == "admin_request" and ctx.get("is_admin"):
                return self._handle_admin_request(entities, ctx)
        except Exception as exc:
            logger.exception("[Nexus] error en routing: %s", exc)

        # 5. Default — respuesta genérica
        return self.writer_agent.redact_message(
            "No entendí bien tu solicitud. Puedes preguntarme por: idiomas y niveles disponibles, "
            "horarios, precios, cómo matricularte, o el estado de tu matrícula. ¿En qué te ayudo?"
        )

    # ── Clasificación ───────────────────────────────────────────────────────

    def _determine_intent_and_entities(self, message, ctx):
        m = (message or "").lower()

        if any(k in m for k in ["matricular", "matricularme", "matricula", "matrícula",
                                 "inscribir", "inscripción", "inscripcion"]):
            return "solicitar_matricula", self._extract_enroll_entities(message)
        if any(k in m for k in ["pago", "pagar", "link de pago", "yape", "plin", "mercado pago"]):
            return "solicitar_pago", {}
        if any(k in m for k in ["mi matricula", "mi matrícula", "mi curso", "mis cursos",
                                 "ya me inscribí", "estado de mi", "como va mi"]):
            return "consultar_mi_estado", {}
        if any(k in m for k in ["disponibilidad", "secciones", "grupos", "cupos", "horarios",
                                 "qué cursos", "que cursos", "qué idiomas", "que idiomas",
                                 "ofrecen", "tienen"]):
            return "consulta_oferta", self._extract_enroll_entities(message)
        if any(k in m for k in ["precio", "costo", "cuanto cuesta", "cuánto cuesta",
                                 "tarifa", "descuento"]):
            return "consulta_precio", self._extract_enroll_entities(message)
        if any(k in m for k in ["política", "politica", "devolución", "devolucion",
                                 "certificado", "asistencia", "reglamento", "modalidad",
                                 "virtual", "presencial"]):
            return "consultar_servicios", {"tema": m}
        if any(k in m for k in ["admin", "administrador", "reporte", "reportes",
                                 "gestión", "gestion"]):
            return "admin_request", {}
        return "otro", {}

    def _extract_enroll_entities(self, message):
        m = (message or "").lower()
        idioma = None
        for code, words in {
            "ENG": ["ingles", "inglés", "english"],
            "FRA": ["frances", "francés", "french", "francais"],
            "POR": ["portugues", "portugués", "portuguese"],
            "JPN": ["japones", "japonés", "japanese", "nihongo"],
            "ITA": ["italiano", "italian"],
            "CHI": ["chino", "mandarin", "mandarín", "chinese"],
        }.items():
            if any(w in m for w in words):
                idioma = code
                break

        nivel = None
        for code in ["a1", "a2", "b1", "b2", "c1", "c2"]:
            if code in m:
                nivel = code.upper()
                break

        modalidad = None
        if "virtual" in m or "online" in m or "remoto" in m:
            modalidad = "VIRTUAL"
        elif "presencial" in m or "aula" in m:
            modalidad = "PRESENCIAL"
        elif "hibrid" in m or "híbrid" in m:
            modalidad = "HIBRIDA"

        return {"idioma": idioma, "nivel": nivel, "modalidad": modalidad}

    # ── Handlers ─────────────────────────────────────────────────────────

    def _handle_oferta(self, entities, ctx):
        result = self.query_agent.check_open_sections(
            entities.get("idioma"), entities.get("nivel"), entities.get("modalidad")
        )
        if isinstance(result, str):
            return self.writer_agent.redact_message(result)

        rows = result.get("rows", []) if isinstance(result, dict) else []
        if not rows:
            filtros = " / ".join([v for v in [entities.get("idioma"),
                                              entities.get("nivel"),
                                              entities.get("modalidad")] if v]) or "(sin filtros)"
            return self.writer_agent.redact_message(
                f"No encontré secciones abiertas para: {filtros}.\n"
                "¿Quieres probar otro idioma, nivel o modalidad?"
            )

        lines = ["📚 Secciones abiertas:"]
        for r in rows[:8]:
            lines.append(
                f"• *{r['codigo']}* — {r['idioma']} {r['nivel_codigo']} ({r['modalidad'].lower()})\n"
                f"   ⏰ {r['horario']} | 📅 {r['fecha_inicio']} → {r['fecha_fin']}\n"
                f"   👥 {r['cupos_disponibles']} cupos | 💰 S/. {float(r['precio_base']):.2f}"
            )
        lines.append("\n¿Quieres matricularte en alguna? Indícame el código (p.ej. ENG-A1-2026-1-MAR).")
        return self.writer_agent.redact_message("\n".join(lines))

    def _handle_precio(self, entities, ctx):
        # Política de descuentos vía RAG + precios vía DB
        rag_resp = self.knowledge_agent.query_knowledge("descuentos", ctx.get("user_id"))
        offer    = self._handle_oferta(entities, ctx)
        return self.writer_agent.redact_message(
            f"{offer}\n\n💡 *Descuentos vigentes:*\n{rag_resp}"
        )

    def _handle_matricula(self, entities, ctx):
        profile = ctx.get("profile") or {}
        doc_identidad = profile.get("doc_identidad")

        # Paso 1 — falta DNI
        if not doc_identidad:
            return self.writer_agent.redact_message(
                "Para registrar tu matrícula necesito primero tu documento de identidad "
                "(DNI, carnet de extranjería o pasaporte). "
                "Cuando me lo compartas te muestro las secciones disponibles."
            )

        # Paso 2 — mostrar oferta
        oferta = self._handle_oferta(entities, ctx)
        return self.writer_agent.redact_message(
            f"Perfecto, ya tengo tu documento ({doc_identidad}). 📝\n"
            f"Estas son las secciones disponibles:\n\n{oferta}\n\n"
            "Cuando confirmes el código de sección, generaré tu matrícula y link de pago."
        )

    def _handle_pago(self, entities, ctx):
        """Genera un link de pago si el estudiante tiene matrícula PENDIENTE."""
        enrollment = self.query_agent.get_active_enrollment(ctx.get("user_id"))
        if not enrollment:
            return self.writer_agent.redact_message(
                "No encuentro una matrícula pendiente a tu nombre. ¿Quieres empezar una nueva matrícula?"
            )
        if enrollment.get("estado") != "PENDIENTE":
            return self.writer_agent.redact_message(
                f"Tu matrícula actual está en estado *{enrollment.get('estado')}*, "
                "no requiere generar un nuevo pago."
            )

        ref = f"MAT_{enrollment['id']}"
        result = self.payment_agent.generate_payment_link(
            float(enrollment["monto_total"]), ref, ctx.get("user_id")
        )
        if not isinstance(result, dict) or not result.get("link"):
            return self.writer_agent.redact_message(
                "No pude generar tu link de pago en este momento. Intenta de nuevo más tarde."
            )

        return self.writer_agent.redact_message(
            f"💳 Aquí está tu enlace de pago por S/. {float(enrollment['monto_total']):.2f}:\n"
            f"{result['link']}\n\n"
            "Una vez completes el pago, tu matrícula quedará *confirmada* automáticamente."
        )

    def _handle_mi_estado(self, ctx):
        enrollment = self.query_agent.get_active_enrollment(ctx.get("user_id"))
        if not enrollment:
            return self.writer_agent.redact_message(
                "Aún no tienes una matrícula activa. ¿Quieres que te ayude a inscribirte?"
            )
        return self.writer_agent.redact_message(
            f"📋 *Tu matrícula actual:*\n"
            f"• Curso: {enrollment['idioma']} {enrollment['nivel']}\n"
            f"• Sección: {enrollment['seccion_codigo']}\n"
            f"• Horario: {enrollment['horario']}\n"
            f"• Inicia: {enrollment['fecha_inicio']} → Termina: {enrollment['fecha_fin']}\n"
            f"• Monto: S/. {float(enrollment['monto_total']):.2f}\n"
            f"• Estado: *{enrollment['estado']}*"
        )

    def _handle_info_query(self, entities, ctx):
        info = self.knowledge_agent.query_knowledge(
            entities.get("tema", "políticas"), ctx.get("user_id")
        )
        return self.writer_agent.redact_message(info)

    def _handle_admin_request(self, entities, ctx):
        return self.writer_agent.redact_message(
            "Solicitud administrativa recibida. (Detalle del servicio admin en flujo aparte.)"
        )

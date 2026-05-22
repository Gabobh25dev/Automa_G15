"""
System Core — Centro de Idiomas (Automatización Inteligente de Matrículas)
FastAPI HTTP server. Orquesta los AI Agents y MCP Servers.
- Expone /health, /, /webhook-payment (notificaciones desde system_payment)
- Lanza un worker en background que consume la cola Redis 'whatsapp_in'
  y responde vía whatsapp-sender.
"""

import os
import json
import asyncio
import sys
import re
import logging
import httpx
import redis
import redis.asyncio as aioredis
import asyncpg

from collections import deque
from typing import Any
from fastapi import FastAPI, Request, HTTPException
from pydantic import BaseModel

# ── MCP Servers (acceso directo en main) ──────────────────────────────────────
from customer_service.mcp_servers.mcp_payments import McpPayments       # noqa: E402
from customer_service.mcp_servers.mcp_router   import execute_sql, execute_dml  # noqa: E402

# ── Authentication (admins) ───────────────────────────────────────────────────
from core_auth_settings import is_admin, get_admin_phones  # noqa: E402

# ── Prompts ──────────────────────────────────────────────────────────────────
from prompts.customer_service.agents import PROMPT_LLM_STUDENT
from prompts.admin_service.agents    import PROMPT_LLM_ADMIN

sys.stdout.reconfigure(line_buffering=True)

logger = logging.getLogger("core")
if not logger.handlers:
    h = logging.StreamHandler(sys.stderr)
    h.setLevel(logging.DEBUG)
    h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(h)
logger.setLevel(logging.DEBUG)


app = FastAPI(title="System Core — Centro de Idiomas")

# ── Config ────────────────────────────────────────────────────────────────────
CORE_PORT                  = int(os.getenv("SYSTEM_CORE_PORT", 8080))
SYSTEM_PAYMENT_URL         = os.getenv("SYSTEM_PAYMENT_URL",         "http://payment-system:8003")
SYSTEM_WHATSAPP_SENDER_URL = os.getenv("SYSTEM_WHATSAPP_SENDER_URL", "http://whatsapp-sender:8001")
OLLAMA_API_URL             = os.getenv("OLLAMA_API_URL",             "http://ai:11434")
OLLAMA_MODEL               = os.getenv("OLLAMA_MODEL",               "qwen2.5:3b-instruct")
CONTEXT_WINDOW_SIZE        = int(os.getenv("CONTEXT_WINDOW_SIZE",    80))
ENROLLMENT_AMOUNT_DEFAULT  = float(os.getenv("ENROLLMENT_AMOUNT_DEFAULT", "450.0"))

DB_CENTRO = {
    "host":     os.getenv("DB_CENTRO_HOST"),
    "port":     int(os.getenv("DB_CENTRO_PORT", 5432)),
    "user":     os.getenv("DB_CENTRO_USER"),
    "password": os.getenv("DB_CENTRO_PASSWORD"),
    "database": os.getenv("DB_CENTRO_NAME"),
}
DB_PAYMENTS = {
    "host":     os.getenv("DB_PAYMENTS_HOST"),
    "port":     int(os.getenv("DB_PAYMENTS_PORT", 5432)),
    "user":     os.getenv("DB_PAYMENTS_USER"),
    "password": os.getenv("DB_PAYMENTS_PASSWORD"),
    "database": os.getenv("DB_PAYMENTS_NAME"),
}

if not all([DB_CENTRO["host"], DB_CENTRO["user"], DB_CENTRO["password"], DB_CENTRO["database"]]):
    raise RuntimeError("Faltan variables de entorno de DB_CENTRO. "
                       "Verificar DB_CENTRO_HOST, DB_CENTRO_USER, DB_CENTRO_PASSWORD, DB_CENTRO_NAME en el .env")

REDIS_HOST     = os.getenv("REDIS_HOST", "redis")
REDIS_PORT     = int(os.getenv("REDIS_PORT", 6379))
REDIS_PASSWORD = os.getenv("REDIS_PASSWORD")

# ── Historial de conversación (en memoria + Redis) ────────────────────────────
_chat_history: dict[str, deque] = {}
_chat_history_lock = asyncio.Lock()


def _format_history(history: list[dict]) -> str:
    if not history:
        return ""
    lines = ["[Historial de conversación anterior]"]
    for msg in history:
        role = "Estudiante" if msg["role"] == "user" else "Asistente"
        lines.append(f"{role}: {msg['content']}")
    lines.append("[Fin del historial]")
    return "\n".join(lines)


async def _get_history(phone: str, r: aioredis.Redis) -> list[dict]:
    async with _chat_history_lock:
        if phone in _chat_history:
            return list(_chat_history[phone])
    try:
        raw = await asyncio.wait_for(r.get(f"chat_history:{phone}"), timeout=5.0)
        if raw:
            data = json.loads(raw)
            async with _chat_history_lock:
                _chat_history[phone] = deque(data, maxlen=CONTEXT_WINDOW_SIZE * 2)
            return data
    except Exception:
        pass
    return []


async def _save_turn(phone: str, user_msg: str, assistant_reply: str, r: aioredis.Redis):
    async with _chat_history_lock:
        if phone not in _chat_history:
            _chat_history[phone] = deque(maxlen=CONTEXT_WINDOW_SIZE * 2)
        _chat_history[phone].append({"role": "user",      "content": user_msg})
        _chat_history[phone].append({"role": "assistant", "content": assistant_reply})
    try:
        history = list(_chat_history[phone])
        await r.set(
            f"chat_history:{phone}",
            json.dumps(history),
            ex=int(os.getenv("REDIS_TTL_CHAT", 1800)),
        )
    except Exception:
        pass


# ── Health check ──────────────────────────────────────────────────────────────

@app.get("/health")
async def health_check():
    checks = {}
    try:
        r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, password=REDIS_PASSWORD,
                        socket_connect_timeout=3, decode_responses=True)
        r.ping()
        checks["redis"] = "ok"
        r.close()
    except Exception:
        checks["redis"] = "error"

    try:
        pool = await asyncpg.create_pool(**DB_CENTRO, timeout=3, min_size=1, max_size=2)
        async with pool.acquire() as conn:
            await conn.fetchval("SELECT 1")
        await pool.close()
        checks["db_centro"] = "ok"
    except Exception:
        checks["db_centro"] = "error"

    try:
        pool = await asyncpg.create_pool(**DB_PAYMENTS, timeout=3, min_size=1, max_size=2)
        async with pool.acquire() as conn:
            await conn.fetchval("SELECT 1")
        await pool.close()
        checks["db_payments"] = "ok"
    except Exception:
        checks["db_payments"] = "error"

    try:
        async with httpx.AsyncClient(timeout=3) as client:
            resp = await client.get(f"{SYSTEM_PAYMENT_URL}/health")
        checks["payment_system"] = "ok" if resp.status_code == 200 else "down"
    except Exception:
        checks["payment_system"] = "error"

    try:
        async with httpx.AsyncClient(timeout=3) as client:
            resp = await client.get(f"{OLLAMA_API_URL}/api/tags")
        checks["ollama"] = "ok" if resp.status_code == 200 else "down"
    except Exception:
        checks["ollama"] = "error"

    return checks


# ── Llamadas al LLM (Ollama) ──────────────────────────────────────────────────

async def _ollama_chat(system_prompt: str, user_message: str, history: list[dict]) -> str:
    history_block = _format_history(history)
    full_user = f"{history_block}\n\nMensaje actual: {user_message}" if history_block else user_message

    payload = {
        "model": OLLAMA_MODEL,
        "stream": False,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user",   "content": full_user},
        ],
    }
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(f"{OLLAMA_API_URL}/api/chat", json=payload)
        if resp.status_code != 200:
            logger.error("Ollama %s: %s", resp.status_code, resp.text[:200])
            return "En este momento el asistente está sobrecargado, intenta de nuevo en unos minutos."
        data = resp.json()
        return (data.get("message") or {}).get("content", "").strip() \
               or "No tengo una respuesta para eso ahora mismo."
    except Exception as e:
        logger.exception("Ollama excepción: %s", e)
        return "Tuve un problema técnico al pensar tu respuesta. Intenta de nuevo, por favor."


async def _build_reply(text: str, name: str, history: list[dict]) -> str:
    """Pipeline simplificado para el flujo cliente: usa el system prompt del estudiante + el LLM."""
    system_prompt = PROMPT_LLM_STUDENT + f"\n\nNombre del estudiante: {name}"
    return await _ollama_chat(system_prompt, text, history)


async def _build_reply_admin(text: str, name: str, history: list[dict], is_adm: bool) -> str:
    """Pipeline para admin (usa el system prompt admin)."""
    base = PROMPT_LLM_ADMIN if is_adm else PROMPT_LLM_STUDENT
    system_prompt = base + f"\n\nUsuario: {name} ({'admin' if is_adm else 'estudiante'})"
    return await _ollama_chat(system_prompt, text, history)


# ── Generación de link de pago (intención de pago detectada en texto) ─────────

def _detect_payment_intent(text: str) -> bool:
    t = (text or "").lower()
    return any(k in t for k in [
        "pagar", "pago", "link de pago", "yape", "plin",
        "matricularme", "matricular", "inscribirme", "inscribir",
        "quiero matricularme", "quiero inscribirme",
    ])


async def _generate_payment_link(phone: str, name: str, text: str) -> str | None:
    """Genera un link de pago para una matrícula. Si el estudiante todavía no tiene
    matrícula creada, usa WA_<telefono> como external_reference temporal."""
    try:
        mp = McpPayments()
        # Buscamos primero matrícula PENDIENTE
        pool = await asyncpg.create_pool(**DB_CENTRO, timeout=10, min_size=1, max_size=2)
        amount = ENROLLMENT_AMOUNT_DEFAULT
        ref    = f"WA_{phone}"
        try:
            async with pool.acquire() as conn:
                row = await conn.fetchrow(
                    "SELECT e.id, e.monto_total FROM enrollments e "
                    "JOIN students s ON e.student_id = s.id "
                    "JOIN estado_matricula em ON e.id_estado = em.id "
                    "WHERE s.whatsapp_number = $1 AND em.codigo = 'PENDIENTE' "
                    "ORDER BY e.created_at DESC LIMIT 1",
                    phone,
                )
                if row:
                    amount = float(row["monto_total"])
                    ref    = f"MAT_{row['id']}"
        finally:
            await pool.close()

        result = mp.generate_payment_link(amount, ref, phone)
        link = result.get("link") if isinstance(result, dict) else None
        if not link:
            return None
        return (f"💳 Aquí está tu enlace de pago por S/. {amount:.2f}:\n{link}\n"
                "Una vez completes el pago, tu matrícula quedará confirmada automáticamente.")
    except Exception as e:
        logger.warning("[PAYMENT] Error generando link: %s", e)
        return None


async def _send_wa_message(phone: str, message: str):
    """Envía un mensaje al whatsapp-sender."""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            await client.post(
                f"{SYSTEM_WHATSAPP_SENDER_URL}/send-message",
                json={"to": phone, "type": "text", "text": {"body": message}},
            )
    except Exception as e:
        logger.warning("[WA SEND] no se pudo enviar a %s: %s", phone, e)


# ── Webhook desde payment-system ──────────────────────────────────────────────

class PaymentNotification(BaseModel):
    payment_id: str
    status: str
    external_reference: str | None = None
    amount: float | None = None


@app.post("/webhook-payment")
async def webhook_payment(notification: PaymentNotification):
    """
    Recibe notificaciones de pago desde system_payment.
    Si el pago está APROBADO y la external_reference es MAT_<id>, marca la matrícula
    como CONFIRMADA y notifica al estudiante por WhatsApp.
    """
    logger.info("[/webhook-payment] %s — %s — ref=%s",
                notification.payment_id, notification.status,
                notification.external_reference)

    if notification.status != "approved":
        return {"status": "ignored", "reason": f"status={notification.status}"}

    ref = notification.external_reference or ""
    if not ref.startswith("MAT_"):
        return {"status": "ignored", "reason": "no matricula reference"}

    try:
        enrollment_id = int(ref.replace("MAT_", "").split("_")[0])
    except ValueError:
        return {"status": "ignored", "reason": "bad reference"}

    # Confirmar la matrícula y obtener el teléfono del estudiante
    try:
        pool = await asyncpg.create_pool(**DB_CENTRO, timeout=10, min_size=1, max_size=2)
        try:
            async with pool.acquire() as conn:
                row = await conn.fetchrow(
                    "SELECT s.whatsapp_number, s.name, c.nombre AS curso "
                    "FROM enrollments e "
                    "JOIN students s ON e.student_id = s.id "
                    "JOIN sections  sec ON e.section_id = sec.id "
                    "JOIN courses   c  ON sec.id_curso  = c.id "
                    "WHERE e.id = $1",
                    enrollment_id,
                )
                if not row:
                    return {"status": "ignored", "reason": "enrollment not found"}
                # Confirmar (via execute_dml — síncrono)
                r1 = execute_dml(
                    "UPDATE enrollments "
                    "SET id_estado = (SELECT id FROM estado_matricula WHERE codigo='CONFIRMADA') "
                    "WHERE id = $1 "
                    "  AND id_estado = (SELECT id FROM estado_matricula WHERE codigo='PENDIENTE')",
                    [enrollment_id],
                )
                if r1.get("success") and r1.get("rows_affected", 0) > 0:
                    execute_dml(
                        "UPDATE sections SET cupo_actual = cupo_actual + 1 "
                        "WHERE id = (SELECT section_id FROM enrollments WHERE id = $1)",
                        [enrollment_id],
                    )
                # Notificar
                msg = (f"✅ ¡Hola {row['name']}! Tu pago fue aprobado y tu matrícula en *{row['curso']}* "
                       "ha sido confirmada. Te enviaremos los detalles de inicio por WhatsApp.")
                await _send_wa_message(row["whatsapp_number"], msg)
                return {"status": "ok", "enrollment": enrollment_id}
        finally:
            await pool.close()
    except Exception as e:
        logger.exception("[/webhook-payment] error: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


# ── Worker WhatsApp ───────────────────────────────────────────────────────────

async def _worker_wa():
    """Consume la cola 'whatsapp_in' y responde."""
    r = None
    logger.info("[WA WORKER] Worker iniciado")
    while True:
        try:
            if r is None:
                r = aioredis.Redis(host=REDIS_HOST, port=REDIS_PORT,
                                   password=REDIS_PASSWORD, decode_responses=True)
                await r.ping()

            processed = 0
            while True:
                try:
                    raw = await r.brpop("whatsapp_in", timeout=2)
                    if not raw:
                        continue
                    _, payload_str = raw
                    payload = json.loads(payload_str)
                    msg = _extract_wa_message(payload)
                    if not msg:
                        continue
                    text  = (msg.get("text") or "").strip()
                    if not text:
                        continue
                    processed += 1
                    logger.info(
                        "[WA WORKER] #%d de %s (%s): %r",
                        processed, msg["phone"], msg.get("name","?"), text[:80],
                    )

                    is_adm = is_admin(msg["phone"])

                    # Seguridad — admins inmunes
                    from customer_service.mcp_servers.mcp_security import McpSecurity
                    sec = McpSecurity()
                    if not is_adm and not sec.validate_sender(msg["phone"]):
                        logger.warning("[WA WORKER] Remitente no autorizado %s", msg["phone"])
                        continue
                    if not is_adm and not sec.validate_message_content(text, msg["phone"]):
                        logger.warning("[WA WORKER] Contenido bloqueado de %s", msg["phone"])
                        await _send_wa_message(
                            msg["phone"],
                            "Lo siento, no puedo procesar ese mensaje. Contacta a recepción si crees que es un error.",
                        )
                        continue

                    # Historial
                    history: list[dict] = []
                    try:
                        history = await asyncio.wait_for(
                            _get_history(msg["phone"], r), timeout=5.0,
                        )
                    except Exception as e:
                        logger.warning("[HISTORY] %s", e)

                    # Detectar intención de pago
                    payment_note = None
                    if not is_adm and _detect_payment_intent(text):
                        payment_note = await _generate_payment_link(
                            msg["phone"], msg.get("name", "Estudiante"), text,
                        )

                    # Generar respuesta (LLM o agente admin)
                    try:
                        async def _do_build() -> str:
                            if is_adm:
                                # Admin: usar el NexusAgent de admin para comandos estructurados
                                # + LLM para mensajes libres
                                if any(k in text.lower() for k in
                                       ["reporte", "secciones", "confirmar", "cancelar", "ayuda"]):
                                    from admin_service.agents.nexus_agent import NexusAgent as AdminNexus
                                    mcp = _build_mcp_servers()
                                    return AdminNexus(mcp).process_request(text, msg["phone"])
                                return await _build_reply_admin(
                                    text, msg.get("name", "Admin"), history[-20:], True,
                                )
                            return await _build_reply(text, msg.get("name", "Estudiante"), history)

                        reply = await asyncio.wait_for(_do_build(), timeout=45.0)
                    except asyncio.TimeoutError:
                        logger.error("[WA WORKER] Timeout 45s procesando %s", msg["phone"])
                        reply = "La consulta tardó demasiado. Intenta de nuevo en un momento."
                    except Exception as e:
                        logger.error("[WA WORKER] LLM falló: %s", e)
                        reply = "Gracias por tu mensaje. En este momento el asistente no está disponible."

                    if payment_note:
                        reply = f"{payment_note}\n\n{reply}"

                    await _send_wa_message(msg["phone"], reply)
                    await _save_turn(msg["phone"], text, reply, r)

                except Exception as e:
                    logger.error("[WA WORKER] Error procesando: %s", e, exc_info=True)
                    await asyncio.sleep(1)

        except Exception as e:
            logger.error("[WA WORKER] Error crítico: %s", e, exc_info=True)
            logger.info("[WA WORKER] Reiniciando en 5s...")
            try:
                if r is not None:
                    await r.close()
            except Exception:
                pass
            r = None
            await asyncio.sleep(5)
        except asyncio.CancelledError:
            logger.info("[WA WORKER] Cancelado")
            break


def _build_mcp_servers() -> dict:
    """Construye el dict de MCP servers usado por los agentes."""
    from customer_service.mcp_servers.mcp_database  import McpDatabase
    from customer_service.mcp_servers.mcp_messenger import McpMessenger
    from customer_service.mcp_servers.mcp_payments  import McpPayments as MP
    from customer_service.mcp_servers.mcp_rag       import McpRag
    from customer_service.mcp_servers.mcp_security  import McpSecurity
    from customer_service.mcp_servers.mcp_whatsapp  import McpWhatsapp
    return {
        "database":  McpDatabase(),
        "messenger": McpMessenger(),
        "payments":  MP(),
        "rag":       McpRag(),
        "security":  McpSecurity(),
        "whatsapp":  McpWhatsapp(),
    }


def _extract_wa_message(payload: dict) -> dict | None:
    """
    Extrae {phone, name, text} desde el payload de Meta WhatsApp Cloud API.
    Estructura típica: entry[0].changes[0].value.messages[0]
    """
    try:
        entry  = payload.get("entry", [])[0]
        change = entry.get("changes", [])[0]
        value  = change.get("value", {})
        msgs   = value.get("messages")
        if not msgs:
            return None
        m       = msgs[0]
        phone   = m.get("from")
        text    = (m.get("text") or {}).get("body") or ""
        name    = ((value.get("contacts") or [{}])[0].get("profile") or {}).get("name", "Estudiante")
        return {"phone": phone, "name": name, "text": text}
    except (IndexError, KeyError, TypeError):
        return None


# ── Endpoints públicos ────────────────────────────────────────────────────────

@app.get("/")
async def root():
    return {"service": "core", "status": "running", "port": CORE_PORT,
            "domain": "Centro de Idiomas"}


class LLMTestRequest(BaseModel):
    message: str
    name: str = "Estudiante"


@app.post("/")
async def test_llm(body: LLMTestRequest):
    """Test rápido del LLM sin pasar por WhatsApp."""
    try:
        r = aioredis.Redis(host=REDIS_HOST, port=REDIS_PORT,
                           password=REDIS_PASSWORD, decode_responses=True)
        history = await _get_history("test_llm", r)
        reply = await _build_reply(body.message, body.name, history)
        await _save_turn("test_llm", body.message, reply, r)
        await r.close()
        return {"reply": reply}
    except Exception as e:
        return {"reply": f"Error: {e}"}


# ── Startup ──────────────────────────────────────────────────────────────────

@app.on_event("startup")
async def _launch_worker():
    get_admin_phones()
    asyncio.create_task(_worker_wa())
    logger.info("[STARTUP] Worker WA lanzado, OLLAMA=%s, modelo=%s",
                OLLAMA_API_URL, OLLAMA_MODEL)

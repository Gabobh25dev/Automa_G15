"""
Gestión de administradores autorizados.
Los números administradores se leen desde la variable de entorno ADMIN_PHONES
(separados por coma) en el .env del core. Ejemplo:

    ADMIN_PHONES=51999111222,51977972106
"""

import os
import logging

logger = logging.getLogger(__name__)

_admin_cache: set[str] | None = None


def _normalize(phone: str) -> str:
    """Normaliza un número: solo dígitos, sin '+' ni espacios."""
    if not phone:
        return ""
    return "".join(ch for ch in str(phone) if ch.isdigit())


def get_admin_phones() -> set[str]:
    """Devuelve el conjunto de teléfonos administradores normalizados."""
    global _admin_cache
    if _admin_cache is not None:
        return _admin_cache

    raw = os.getenv("ADMIN_PHONES", "")
    phones = {_normalize(p) for p in raw.split(",") if p.strip()}
    _admin_cache = phones
    logger.info(f"[AUTH] Admins cargados: {len(phones)} número(s)")
    return phones


def is_admin(phone: str) -> bool:
    """Indica si un número está en la lista de administradores."""
    return _normalize(phone) in get_admin_phones()


def reload_admin_phones() -> set[str]:
    """Recarga la lista desde el .env (útil después de actualizar la variable)."""
    global _admin_cache
    _admin_cache = None
    return get_admin_phones()

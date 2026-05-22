"""
Utilidades de fecha y hora en zona horaria de Perú (UTC-5).
Usadas tanto por los agentes (vía McpDateTime) como por el Core.
"""

from datetime import datetime, timedelta, timezone

# Perú no usa horario de verano, UTC-5 fijo
PERU_TZ = timezone(timedelta(hours=-5))

_DIAS = {
    0: "lunes",
    1: "martes",
    2: "miércoles",
    3: "jueves",
    4: "viernes",
    5: "sábado",
    6: "domingo",
}

_FERIADOS_PE_2026 = {
    "2026-01-01", "2026-04-02", "2026-04-03", "2026-05-01",
    "2026-06-29", "2026-07-23", "2026-07-28", "2026-07-29",
    "2026-08-06", "2026-08-30", "2026-10-08", "2026-11-01",
    "2026-12-08", "2026-12-09", "2026-12-25",
}


def now_peru() -> datetime:
    """Devuelve datetime actual en zona horaria de Perú."""
    return datetime.now(PERU_TZ)


def current_iso() -> str:
    """Fecha y hora actual en formato ISO 8601."""
    return now_peru().isoformat(timespec="seconds")


def current_pretty() -> str:
    """Fecha y hora amigable: '21 de mayo de 2026, 15:30'."""
    dt = now_peru()
    meses = ["enero", "febrero", "marzo", "abril", "mayo", "junio",
             "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
    return f"{dt.day} de {meses[dt.month - 1]} de {dt.year}, {dt.strftime('%H:%M')}"


def current_date() -> str:
    """Solo la fecha actual: 'YYYY-MM-DD'."""
    return now_peru().strftime("%Y-%m-%d")


def current_time() -> str:
    """Solo la hora actual: 'HH:MM:SS'."""
    return now_peru().strftime("%H:%M:%S")


def day_of_week() -> str:
    """Día de la semana actual en español."""
    return _DIAS[now_peru().weekday()]


def is_holiday(date_str: str | None = None, country: str = "PE") -> bool:
    """Indica si la fecha dada (o hoy) es feriado."""
    if country.upper() != "PE":
        return False
    if date_str is None:
        date_str = current_date()
    return date_str in _FERIADOS_PE_2026

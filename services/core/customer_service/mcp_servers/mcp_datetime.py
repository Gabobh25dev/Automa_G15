"""
MCP Server McpDateTime — fecha y hora actual en Perú (UTC-5).
Delega en herramientas/datetime_utils.py para mantener una sola fuente de verdad.
"""

import sys
import os

# Permitir import desde /core
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))

try:
    from herramientas.datetime_utils import (
        now_peru, current_iso, current_pretty, current_date,
        current_time, day_of_week, is_holiday,
    )
except ImportError:
    # Fallback en caso de que el path no esté disponible
    from datetime import datetime, timezone, timedelta
    _PERU_TZ = timezone(timedelta(hours=-5))

    def now_peru(): return datetime.now(_PERU_TZ)
    def current_iso(): return now_peru().isoformat(timespec="seconds")
    def current_pretty(): return now_peru().strftime("%d/%m/%Y %H:%M")
    def current_date(): return now_peru().strftime("%Y-%m-%d")
    def current_time(): return now_peru().strftime("%H:%M:%S")
    def day_of_week(): return now_peru().strftime("%A")
    def is_holiday(date_str=None, country="PE"): return False


def get_current_datetime(format: str = "pretty") -> dict:
    fmt = (format or "pretty").lower()
    if fmt == "iso":     return {"result": current_iso()}
    if fmt == "date":    return {"result": current_date()}
    if fmt == "time":    return {"result": current_time()}
    if fmt == "datetime":return {"result": f"{current_date()} {current_time()}"}
    return {"result": current_pretty()}


class McpDateTime:
    def __init__(self): pass

    def get_current_datetime(self, format: str = "pretty"):
        return get_current_datetime(format)

    def get_current_date(self):
        return {"result": current_date()}

    def get_current_time(self):
        return {"result": current_time()}

    def get_day_of_week(self):
        return {"result": day_of_week()}

    def is_today_holiday(self, country: str = "PE"):
        return {"result": is_holiday(country=country)}

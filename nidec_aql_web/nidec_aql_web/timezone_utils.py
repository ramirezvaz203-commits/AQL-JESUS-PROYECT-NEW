"""
Utilidades de zona horaria local para el sistema Nidec AQL (Reynosa / Monterrey).
Convierte fechas UTC almacenadas por Django (`USE_TZ=True`) a la hora local
operativa (`America/Monterrey`) al renderizar vistas, JSON y reportes Excel.
"""

from datetime import datetime, timezone as dt_timezone
from zoneinfo import ZoneInfo

from django.conf import settings
from django.utils import timezone


def obtener_zona_horaria_local():
    """Retorna la zona horaria operativa configurada (`LOCAL_TIME_ZONE`, por defecto America/Monterrey)."""
    tz_name = getattr(settings, 'LOCAL_TIME_ZONE', 'America/Monterrey')
    try:
        return ZoneInfo(tz_name)
    except Exception:
        return ZoneInfo('America/Monterrey')


def ahora_local():
    """Retorna el datetime actual en la zona horaria local operativa (sin tzinfo)."""
    return timezone.now().astimezone(obtener_zona_horaria_local()).replace(tzinfo=None)


def convertir_a_hora_local(dt):
    """
    Convierte un datetime UTC (aware o naive) a hora local operativa (naive),
    evitando que los filtros de plantilla `|date` o `.strftime()` muestren hora UTC (+6h).
    """
    if dt is None or not isinstance(dt, datetime):
        return dt
    dt_utc = dt if timezone.is_aware(dt) else dt.replace(tzinfo=dt_timezone.utc)
    return dt_utc.astimezone(obtener_zona_horaria_local()).replace(tzinfo=None)

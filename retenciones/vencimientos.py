"""Fecha límite del 350 según el calendario tributario y el último dígito del NIT."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

CONFIG = Path(__file__).resolve().parent.parent / "config"


def ultimo_digito(nit: str) -> str | None:
    """Último dígito del NIT sin el dígito de verificación (lo que va después del guion)."""
    base = "".join(ch for ch in (nit or "").split("-")[0] if ch.isdigit())
    return base[-1] if base else None


def vencimiento(nit: str, periodo: str) -> dict | None:
    dig = ultimo_digito(nit)
    if dig is None:
        return None
    for ruta in sorted(CONFIG.glob("calendario_retencion_*.json")):
        cal = json.loads(ruta.read_text(encoding="utf-8"))
        if periodo in cal["plazos"]:
            return {"fecha": date.fromisoformat(cal["plazos"][periodo][dig]), "digito": dig,
                    "tipo": cal["tipo"], "fuente": cal["fuente"]}
    return None


def oportunidad(venc: dict, fecha_presentacion: date | None, hoy: date | None = None) -> str:
    hoy = hoy or date.today()
    if fecha_presentacion:
        if fecha_presentacion <= venc["fecha"]:
            return f"Presentada a tiempo el {fecha_presentacion.isoformat()}"
        meses = ((fecha_presentacion.year - venc["fecha"].year) * 12 + fecha_presentacion.month - venc["fecha"].month
                 + (1 if fecha_presentacion.day > venc["fecha"].day else 0))
        return (f"EXTEMPORÁNEA: presentada {(fecha_presentacion - venc['fecha']).days} días después; "
                f"sanción art. 641 E.T.: 5 % del total de retenciones por {meses} mes(es) o fracción (mínimo 10 UVT)")
    dias = (venc["fecha"] - hoy).days
    return f"Faltan {dias} días" if dias >= 0 else f"VENCIDA hace {-dias} días"

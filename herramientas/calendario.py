"""Calendario de retención en la fuente: festivos de Colombia y plazos por último dígito del NIT.

Desde el Decreto 2229 de 2023 los plazos se fijan en días hábiles. En 2026 la retención mensual
vence, para los dígitos 1 a 9 y 0, entre el 7.º y el 16.º día hábil del mes siguiente.
Este módulo calcula esas fechas para cualquier año; sirven como calendario PROVISIONAL hasta que
salga el decreto del año, que siempre prevalece.
"""

from __future__ import annotations

import json
import sys
from datetime import date, timedelta


def pascua(anio: int) -> date:
    a, b, c = anio % 19, anio // 100, anio % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mes = (h + l - 7 * m + 114) // 31
    dia = (h + l - 7 * m + 114) % 31 + 1
    return date(anio, mes, dia)


def _lunes(d: date) -> date:
    return d + timedelta(days=(7 - d.weekday()) % 7)


def festivos(anio: int) -> set[date]:
    p = pascua(anio)
    fijos = [date(anio, 1, 1), date(anio, 5, 1), date(anio, 7, 20), date(anio, 8, 7), date(anio, 12, 8),
             date(anio, 12, 25), p - timedelta(days=3), p - timedelta(days=2)]
    emiliani = [date(anio, 1, 6), date(anio, 3, 19), date(anio, 6, 29), date(anio, 8, 15), date(anio, 10, 12),
                date(anio, 11, 1), date(anio, 11, 11), p + timedelta(days=39), p + timedelta(days=60),
                p + timedelta(days=68)]
    if anio >= 2026:  # Nuestra Señora del Rosario de Chiquinquirá (9 de julio), Ley 2578 de 2026
        emiliani.append(date(anio, 7, 9))
    dias = set(fijos) | {_lunes(d) for d in emiliani}
    # Día cívico: tercer viernes de abril (Decreto 500 de 2024); la DIAN lo trata como no hábil.
    primero = date(anio, 4, 1)
    dias.add(primero + timedelta(days=(4 - primero.weekday()) % 7 + 14))
    return dias


def dias_habiles(anio: int, mes: int) -> list[date]:
    no = festivos(anio)
    d, out = date(anio, mes, 1), []
    while d.month == mes:
        if d.weekday() < 5 and d not in no:
            out.append(d)
        d += timedelta(days=1)
    return out


def retencion_anio(anio_vencimiento_inicial: int) -> dict:
    """Plazos de los periodos enero..diciembre de un año: vencen de febrero de ese año a enero del siguiente."""
    out = {}
    for periodo in range(1, 13):
        anio, mes = (anio_vencimiento_inicial, periodo + 1) if periodo < 12 else (anio_vencimiento_inicial + 1, 1)
        habiles = dias_habiles(anio, mes)
        out[f"{anio_vencimiento_inicial}-{periodo:02d}"] = {str(dig % 10): habiles[5 + dig].isoformat()
                                                           for dig in range(1, 11)}
    return out


if __name__ == "__main__":
    print(json.dumps(retencion_anio(int(sys.argv[1])), indent=1))

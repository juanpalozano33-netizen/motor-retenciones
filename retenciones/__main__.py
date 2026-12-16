"""Uso:
python -m retenciones --auxiliar aux.xls --puc puc.xls \
    --cliente config/cliente.json --periodo 2026-11 --salida out/
python -m retenciones --fuente netsuite --cliente config/cliente.json --periodo 2026-11
"""

from __future__ import annotations

import argparse
import calendar
import json
from datetime import date
from pathlib import Path

from .adaptadores import ArchivoAuxiliarXls, NetSuite
from .formulario350 import casillas_350
from .informe import generar
from .motor import analizar

RAIZ = Path(__file__).resolve().parent.parent


def main() -> None:
    p = argparse.ArgumentParser(description="Liquida y valida retenciones desde la contabilidad.")
    p.add_argument("--fuente", choices=["archivo", "netsuite"], default="archivo")
    p.add_argument("--auxiliar", help="Libro auxiliar .xls (fuente archivo)")
    p.add_argument("--puc")
    p.add_argument("--cliente", required=True)
    p.add_argument("--reglas", default=str(RAIZ / "config" / "reglas_2026.json"))
    p.add_argument("--periodo", required=True, help="AAAA-MM")
    p.add_argument("--base-nomina", type=float, default=0.0, help="Base de rentas de trabajo (casilla 77)")
    p.add_argument("--salida", default="out")
    a = p.parse_args()

    anio, mes = map(int, a.periodo.split("-"))
    desde, hasta = date(anio, mes, 1), date(anio, mes, calendar.monthrange(anio, mes)[1])
    reglas = json.loads(Path(a.reglas).read_text(encoding="utf-8"))
    cfg = json.loads(Path(a.cliente).read_text(encoding="utf-8"))

    if a.fuente == "netsuite":
        try:
            from dotenv import load_dotenv
            load_dotenv()
        except ImportError:
            pass
        fuente = NetSuite()
    else:
        if not a.auxiliar:
            p.error("--auxiliar es obligatorio con --fuente archivo")
        fuente = ArchivoAuxiliarXls(a.auxiliar, a.puc)
    res = analizar(fuente.movimientos(desde, hasta), fuente.nombres_cuentas(), reglas, cfg, a.periodo)
    cas = casillas_350(res, reglas, a.base_nomina)

    salida = Path(a.salida)
    salida.mkdir(parents=True, exist_ok=True)
    ruta = salida / f"retenciones_{a.periodo}.xlsx"
    generar(res, cas, str(ruta))

    print(f"Casilla 130 renta: {cas.get(130, 0):,.0f}")
    print(f"Casilla 134 IVA:   {cas.get(134, 0):,.0f}")
    print(f"Casilla 138 total: {cas.get(138, 0):,.0f}")
    for e in ("OMISION", "DIFERENCIA", "REVISAR"):
        print(f"{e}: {sum(1 for h in res.hallazgos if h.estado == e)}")
    for aviso in res.avisos:
        print("AVISO:", aviso)
    print("Informe:", ruta)


if __name__ == "__main__":
    main()

"""Balance de comprobación exportado a Excel: Cuenta, Descripción, Saldo inicial, Débito, Crédito, Saldo final."""

from __future__ import annotations

import re

import xlrd

_CUENTA = re.compile(r"^\d+(\.\d+)*$")


def leer_balance(ruta: str) -> dict[str, dict]:
    hoja = xlrd.open_workbook(ruta).sheet_by_index(0)
    cuentas = {}
    for r in range(hoja.nrows):
        v = hoja.row_values(r)
        codigo = str(v[0]).strip()
        if not _CUENTA.match(codigo) or not isinstance(v[2], float):
            continue
        cuentas[codigo] = {"nombre": str(v[1]).strip(), "inicial": v[2], "debe": float(v[3] or 0),
                           "haber": float(v[4] or 0), "final": float(v[5] or 0)}
    return cuentas

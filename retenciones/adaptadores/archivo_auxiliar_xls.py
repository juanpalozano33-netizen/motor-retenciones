"""Adaptador para el libro auxiliar y el PUC exportados a Excel (.xls).

Formato esperado (el que exporta el software de EMPOCABAL):
- Auxiliar: una fila 'Saldo Inicial' por cuenta (código en la columna A),
  luego sus movimientos con fecha (número de Excel) en la columna A y las
  columnas Tipo, Comprobante, Concepto, Documento, Tercero, Servicio,
  C.costo, Debe, Haber, Saldo.
- PUC: código en la columna A y nombre en la B.
"""

from __future__ import annotations

import re
from datetime import date

import xlrd

from ..modelos import Movimiento
from .base import AdaptadorContable

_CUENTA = re.compile(r"^\d+(\.\d+)*$")


def _texto(valor) -> str:
    if isinstance(valor, float) and valor.is_integer():
        return str(int(valor))
    return str(valor).strip()


class ArchivoAuxiliarXls(AdaptadorContable):
    def __init__(self, ruta_auxiliar: str, ruta_puc: str | None = None):
        self.ruta_auxiliar = ruta_auxiliar
        self.ruta_puc = ruta_puc

    def movimientos(self, desde: date, hasta: date) -> list[Movimiento]:
        libro = xlrd.open_workbook(self.ruta_auxiliar)
        hoja = libro.sheet_by_index(0)
        salida: list[Movimiento] = []
        cuenta = None
        for r in range(hoja.nrows):
            v = hoja.row_values(r)
            a = _texto(v[0])
            if _CUENTA.match(a) and isinstance(v[2], str) and "Saldo Inicial" in v[2]:
                cuenta = a
                continue
            if cuenta is None or not isinstance(v[0], float) or str(v[1]).startswith("TOTALES"):
                continue
            fecha = xlrd.xldate.xldate_as_datetime(v[0], libro.datemode).date()
            if not (desde <= fecha <= hasta):
                continue
            salida.append(Movimiento(
                cuenta=cuenta, fecha=fecha, tipo=_texto(v[1]), comprobante=_texto(v[2]),
                concepto=_texto(v[3]), documento=_texto(v[4]), tercero=_texto(v[5]),
                debe=float(v[8] or 0), haber=float(v[9] or 0),
            ))
        return salida

    def saldos(self) -> dict[str, dict]:
        """Saldo inicial y saldo final que el propio auxiliar informa por cuenta."""
        hoja = xlrd.open_workbook(self.ruta_auxiliar).sheet_by_index(0)
        saldos, cuenta = {}, None
        for r in range(hoja.nrows):
            v = hoja.row_values(r)
            a = _texto(v[0])
            if _CUENTA.match(a) and isinstance(v[2], str) and "Saldo Inicial" in v[2]:
                cuenta = a
                saldos[cuenta] = {"nombre": _texto(v[1]), "inicial": float(v[4] or 0), "final": None}
            elif cuenta and isinstance(v[1], str) and v[1].strip().upper().startswith("TOTALES"):
                saldos[cuenta]["final"] = float(v[4] or 0)
        return saldos

    def nombres_cuentas(self) -> dict[str, str]:
        if not self.ruta_puc:
            return {}
        hoja = xlrd.open_workbook(self.ruta_puc).sheet_by_index(0)
        nombres = {}
        for r in range(hoja.nrows):
            codigo = _texto(hoja.cell_value(r, 0))
            if _CUENTA.match(codigo):
                nombres[codigo] = _texto(hoja.cell_value(r, 1))
        return nombres

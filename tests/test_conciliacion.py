"""Pruebas del cruce auxiliar contra balance, con datos inventados."""

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from retenciones.conciliacion import conciliar_cuentas, cuadre_balance  # noqa: E402
from retenciones.modelos import Movimiento  # noqa: E402


def mov(cuenta, debe, haber):
    return Movimiento(cuenta=cuenta, fecha=date(2026, 11, 5), tipo="CP", comprobante="1", tercero="X",
                      concepto="", debe=debe, haber=haber)


SALDOS = {"2.4.36.05.06": {"nombre": "SERVICIOS 4%", "inicial": 0.0, "final": 40000.0},
          "4.3.95.01": {"nombre": "DEVOLUCIONES", "inicial": 100.0, "final": 150.0}}


def test_cuadra_incluida_cuenta_debito_en_clase_credito():
    bal = {"2.4.36.05.06": {"nombre": "SERVICIOS 4%", "inicial": 0.0, "debe": 0.0, "haber": 40000.0, "final": 40000.0},
           "4.3.95.01": {"nombre": "DEVOLUCIONES", "inicial": 100.0, "debe": 50.0, "haber": 0.0, "final": 150.0}}
    filas = conciliar_cuentas([mov("2.4.36.05.06", 0, 40000), mov("4.3.95.01", 50, 0)], SALDOS, bal)
    assert all(f["observacion"] == "OK" for f in filas)
    assert cuadre_balance(bal) == []


def test_detecta_diferencia_y_cuenta_faltante():
    bal = {"2.4.36.05.06": {"nombre": "SERVICIOS 4%", "inicial": 0.0, "debe": 0.0, "haber": 39000.0, "final": 39000.0},
           "2.4.36.08.01": {"nombre": "COMPRAS", "inicial": 0.0, "debe": 0.0, "haber": 500.0, "final": 500.0}}
    filas = {f["cuenta"]: f["observacion"] for f in conciliar_cuentas([mov("2.4.36.05.06", 0, 40000)],
                                                                     {"2.4.36.05.06": SALDOS["2.4.36.05.06"]}, bal)}
    assert "créditos" in filas["2.4.36.05.06"]
    assert filas["2.4.36.08.01"].startswith("Con movimiento en el balance")


if __name__ == "__main__":
    for nombre, f in list(globals().items()):
        if nombre.startswith("test_"):
            f()
            print("OK", nombre)

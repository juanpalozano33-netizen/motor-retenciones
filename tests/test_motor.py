"""Pruebas con datos inventados (nunca datos reales de clientes).

Ejecutar desde proyecto-c-retenciones:  python -m pytest -q   (o python tests/test_motor.py)
"""

import json
import sys
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from retenciones.formulario350 import casillas_350  # noqa: E402
from retenciones.modelos import Movimiento  # noqa: E402
from retenciones.motor import analizar  # noqa: E402

REGLAS = json.loads((RAIZ / "config" / "reglas_2026.json").read_text(encoding="utf-8"))
CFG = json.loads((RAIZ / "config" / "cliente_ejemplo_empocabal.json").read_text(encoding="utf-8"))
NOMBRES = {"5.1.11.55": "SERVICIO DE MANTENIMIENTO", "5.1.11.14": "MATERIALES Y SUMINISTROS",
           "6.3.60.05": "SERVICIO DE VIGILANCIA", "5.1.11.80": "SERVICIOS PUBLICOS ENERGIA"}
F = date(2026, 11, 10)


def cp(num, tercero, lineas):
    return [Movimiento(cuenta=c, fecha=F, tipo="CP", comprobante=num, tercero=tercero,
                       concepto="PRUEBA", debe=d, haber=h) for c, d, h in lineas]


def correr(movs):
    return analizar(movs, NOMBRES, REGLAS, CFG, "2026-11")


def test_servicio_bien_retenido():
    movs = cp("1", "TALLER FICTICIO S.A.S", [("5.1.11.55", 1_000_000, 0), ("2.4.36.05.06", 0, 40_000),
                                              ("2.4.36.27.01", 0, 5_000), ("2.4.01.01", 0, 955_000)])
    res = correr(movs)
    renta = [h for h in res.hallazgos if h.impuesto == "renta"]
    assert renta[0].estado == "OK" and renta[0].esperada == 40_000
    assert [h.estado for h in res.hallazgos if h.impuesto == "ica"] == ["OK"]


def test_omision_compra_sobre_base():
    movs = cp("2", "FERRETERIA INVENTADA LTDA", [("5.1.11.14", 600_000, 0), ("2.4.01.01", 0, 600_000)])
    h = [h for h in correr(movs).hallazgos if h.impuesto == "renta"][0]
    assert h.estado == "OMISION" and h.esperada == 15_000  # 2,5 % de 600.000 > 10 UVT


def test_compra_bajo_base_no_es_omision():
    movs = cp("3", "FERRETERIA INVENTADA LTDA", [("5.1.11.14", 500_000, 0), ("2.4.01.01", 0, 500_000)])
    assert not [h for h in correr(movs).hallazgos if h.impuesto == "renta"]


def test_vigilancia_sobre_aiu():
    # Factura de 1.190.000 con IVA de 19.000 sobre un AIU de 100.000
    movs = cp("4", "VIGILANCIA DE PRUEBA LTDA", [("6.3.60.05", 1_019_000, 0), ("5.1.20.90.01", 19_000, 0),
                                                 ("2.4.01.01", 0, 1_038_000)])
    h = [h for h in correr(movs).hallazgos if h.impuesto == "renta"][0]
    assert h.estado == "OMISION" and h.base == 100_000 and h.esperada == 2_000


def test_persona_natural_servicios_va_a_revision_383():
    movs = cp("5", "PEDRO PEREZ PRUEBA", [("5.1.11.55", 3_000_000, 0), ("2.4.01.01", 0, 3_000_000)])
    res = correr(movs)
    assert not [h for h in res.hallazgos if h.impuesto == "renta"]
    assert "art. 383" in res.avisos[0]


def test_empresa_servicios_publicos_se_revisa():
    movs = cp("6", "ENERGIA FICTICIA S.A. E.S.P.", [("5.1.11.80", 900_000, 0), ("2.4.01.01", 0, 900_000)])
    h = [h for h in correr(movs).hallazgos if h.impuesto == "renta"][0]
    assert h.estado == "REVISAR"


def test_formulario_suma_omisiones():
    movs = (cp("1", "TALLER FICTICIO S.A.S", [("5.1.11.55", 1_000_000, 0), ("2.4.36.05.06", 0, 40_000),
                                               ("2.4.01.01", 0, 960_000)])
            + cp("2", "FERRETERIA INVENTADA LTDA", [("5.1.11.14", 600_000, 0), ("2.4.01.01", 0, 600_000)]))
    cas = casillas_350(correr(movs), REGLAS)
    assert cas[44] == 40_000 and cas[49] == 15_000 and cas[130] == 55_000 and cas[138] == 55_000


if __name__ == "__main__":
    for nombre, f in list(globals().items()):
        if nombre.startswith("test_"):
            f()
            print("OK", nombre)

"""El cálculo por días hábiles debe reproducir el calendario oficial 2026 y los vencimientos del motor."""

import json
import sys
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "herramientas"))

from calendario import festivos, retencion_anio  # noqa: E402
from retenciones.vencimientos import oportunidad, ultimo_digito, vencimiento  # noqa: E402


def test_regla_reproduce_calendario_2026():
    oficial = json.loads((RAIZ / "config" / "calendario_retencion_2026.json").read_text(encoding="utf-8"))["plazos"]
    assert retencion_anio(2026) == oficial
    assert oficial["2026-11"]["3"] == "2026-12-14"


def test_festivos_nuevos():
    f = festivos(2026)
    assert date(2026, 7, 13) in f and date(2026, 4, 17) in f  # Chiquinquirá y día cívico


def test_vencimiento_por_nit():
    assert ultimo_digito("800050603-7") == "3"
    v = vencimiento("800050603-7", "2026-11")
    assert v["fecha"] == date(2026, 12, 14) and v["tipo"] == "oficial"
    assert oportunidad(v, date(2026, 12, 14)).startswith("Presentada a tiempo")
    assert vencimiento("900123451-0", "2027-01")["tipo"] == "provisional"


if __name__ == "__main__":
    for nombre, f in list(globals().items()):
        if nombre.startswith("test_"):
            f()
            print("OK", nombre)

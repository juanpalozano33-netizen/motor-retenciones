"""Prueba del envío a n8n sin red (respuesta simulada)."""

import io
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from retenciones.ejecutar import enviar_n8n  # noqa: E402


class _Resp(io.BytesIO):
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_envia_json_con_token():
    os.environ["N8N_TOKEN"] = "token-de-prueba"
    visto = {}

    def abrir(req, timeout):
        visto["req"] = req
        return _Resp(b"recibido")

    r = enviar_n8n("https://ejemplo.app.n8n.cloud/webhook/retenciones", {"periodo": {"cliente": "X"}}, abrir=abrir)
    assert r.startswith("200")
    assert visto["req"].headers["X-token"] == "token-de-prueba"
    assert json.loads(visto["req"].data)["periodo"]["cliente"] == "X"


def test_rechaza_http_sin_cifrar():
    try:
        enviar_n8n("http://inseguro/webhook", {})
    except ValueError as e:
        assert "https" in str(e)
    else:
        raise AssertionError("debió rechazar http://")


if __name__ == "__main__":
    for nombre, f in list(globals().items()):
        if nombre.startswith("test_"):
            f()
            print("OK", nombre)

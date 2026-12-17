"""Prueba del servicio web con un cliente inventado (sin red externa)."""

import json
import os
import sys
import tempfile
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from retenciones import servicio  # noqa: E402


def _pedir(url, cuerpo=None, token=None):
    req = urllib.request.Request(url, data=json.dumps(cuerpo).encode() if cuerpo is not None else None,
                                 method="POST" if cuerpo is not None else "GET")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def test_servicio():
    with tempfile.TemporaryDirectory() as d:
        Path(d, "demo.json").write_text(json.dumps({"cliente": "DEMO"}))
        os.environ.update({"MOTOR_TOKEN": "secreto-de-prueba", "CLIENTES_DIR": d, "SALIDA_DIR": d})
        srv = ThreadingHTTPServer(("127.0.0.1", 0), servicio.Manejador)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{srv.server_address[1]}"
        try:
            assert _pedir(base + "/salud") == (200, {"ok": True})
            assert _pedir(base + "/ejecutar", {"cliente": "demo", "periodo": "2026-11"})[0] == 401
            assert _pedir(base + "/ejecutar", {"cliente": "../x", "periodo": "2026-11"}, "secreto-de-prueba")[0] == 400
            assert _pedir(base + "/ejecutar", {"cliente": "otro", "periodo": "2026-11"}, "secreto-de-prueba")[0] == 404
            with mock.patch.object(servicio, "ejecutar", return_value={"casilla_138": 55000}) as m:
                codigo, r = _pedir(base + "/ejecutar", {"cliente": "demo", "periodo": "2026-11"}, "secreto-de-prueba")
            assert codigo == 200 and r == {"ok": True, "casilla_138": 55000}
            assert m.call_args.args[1] == "2026-11"
        finally:
            srv.shutdown()


if __name__ == "__main__":
    test_servicio()
    print("OK test_servicio")

"""Servicio web mínimo para que el agente de n8n ejecute el motor.

    GET  /salud                      -> {"ok": true}
    POST /ejecutar {"cliente": "empocabal", "periodo": "2026-12"}
         Encabezado: Authorization: Bearer <MOTOR_TOKEN>

Variables de entorno:
    MOTOR_TOKEN       token largo y aleatorio (obligatorio)
    CLIENTES_DIR      carpeta con <cliente>.json (configuración y rutas de datos de cada cliente)
    SALIDA_DIR        carpeta donde quedan los informes (por defecto ./out)
    N8N_WEBHOOK_URL   webhook "Retenciones: recibir resultados del motor" (opcional)
    N8N_TOKEN         token de ese webhook (si se usa N8N_WEBHOOK_URL)
    PUERTO            por defecto 8080

Debe publicarse detrás de HTTPS (por ejemplo Caddy o Nginx); el servicio solo escucha en 127.0.0.1
salvo que se defina HOST.
"""

from __future__ import annotations

import hmac
import json
import os
import re
import threading
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .ejecutar import ejecutar

_CLIENTE = re.compile(r"^[a-z0-9_-]{1,40}$")
_PERIODO = re.compile(r"^20\d{2}-(0[1-9]|1[0-2])$")
_candados: dict[str, threading.Lock] = {}


class Manejador(BaseHTTPRequestHandler):
    server_version = "MotorRetenciones/1.0"

    def _responder(self, codigo: int, cuerpo: dict) -> None:
        datos = json.dumps(cuerpo, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(datos)))
        self.end_headers()
        self.wfile.write(datos)

    def _autorizado(self) -> bool:
        esperado = os.environ.get("MOTOR_TOKEN", "")
        recibido = self.headers.get("Authorization", "").removeprefix("Bearer ").strip()
        return bool(esperado) and hmac.compare_digest(esperado, recibido)

    def do_GET(self):  # noqa: N802
        if self.path == "/salud":
            return self._responder(200, {"ok": True})
        self._responder(404, {"error": "no encontrado"})

    def do_POST(self):  # noqa: N802
        if self.path != "/ejecutar":
            return self._responder(404, {"error": "no encontrado"})
        if not self._autorizado():
            return self._responder(401, {"error": "no autorizado"})
        try:
            largo = min(int(self.headers.get("Content-Length", 0)), 10_000)
            pedido = json.loads(self.rfile.read(largo) or b"{}")
        except (ValueError, json.JSONDecodeError):
            return self._responder(400, {"error": "JSON inválido"})
        cliente, periodo = str(pedido.get("cliente", "")), str(pedido.get("periodo", ""))
        if not _CLIENTE.match(cliente) or not _PERIODO.match(periodo):
            return self._responder(400, {"error": "cliente o periodo inválido (periodo AAAA-MM)"})
        ruta_cfg = Path(os.environ.get("CLIENTES_DIR", "clientes")) / f"{cliente}.json"
        if not ruta_cfg.exists():
            return self._responder(404, {"error": f"cliente {cliente} no configurado"})
        candado = _candados.setdefault(cliente, threading.Lock())
        if not candado.acquire(blocking=False):
            return self._responder(409, {"error": f"ya hay una ejecución en curso para {cliente}"})
        try:
            cfg = json.loads(ruta_cfg.read_text(encoding="utf-8"))
            salida = Path(os.environ.get("SALIDA_DIR", "out")) / cliente / periodo
            r = ejecutar(cfg, periodo, salida=str(salida), enviar_url=os.environ.get("N8N_WEBHOOK_URL") or None)
            self._responder(200, {"ok": True, **r})
        except FileNotFoundError as e:
            self._responder(422, {"ok": False, "error": str(e)})
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            self._responder(500, {"ok": False, "error": f"{type(e).__name__}: {e}"})
        finally:
            candado.release()

    def log_message(self, formato, *args):  # sin datos del cuerpo en los registros
        print(f"{self.address_string()} {formato % args}")


def main() -> None:
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass
    if not os.environ.get("MOTOR_TOKEN"):
        raise SystemExit("Defina MOTOR_TOKEN antes de iniciar el servicio")
    host, puerto = os.environ.get("HOST", "127.0.0.1"), int(os.environ.get("PUERTO", "8080"))
    print(f"Motor de retenciones escuchando en http://{host}:{puerto}")
    ThreadingHTTPServer((host, puerto), Manejador).serve_forever()


if __name__ == "__main__":
    main()

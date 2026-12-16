"""Pruebas del adaptador NetSuite sin conexión real (respuestas simuladas)."""

import io
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from retenciones.adaptadores.netsuite import NetSuite, firmar_oauth1, formatear_cuenta_cgn  # noqa: E402

CRED = {"account_id": "1234567_SB1", "consumer_key": "ck", "consumer_secret": "cs",
        "token_id": "tk", "token_secret": "ts"}


def test_firma_coincide_con_oauthlib():
    try:
        from oauthlib.oauth1 import SIGNATURE_HMAC_SHA256, Client
    except ImportError:
        print("  (oauthlib no instalado: se omite)")
        return
    url = "https://1234567-sb1.suitetalk.api.netsuite.com/services/rest/query/v1/suiteql?limit=1000&offset=0"
    propia = firmar_oauth1("POST", url, CRED, nonce="abc123", timestamp="1700000000")
    cliente = Client("ck", client_secret="cs", resource_owner_key="tk", resource_owner_secret="ts",
                     signature_method=SIGNATURE_HMAC_SHA256, nonce="abc123", timestamp="1700000000",
                     realm="1234567_SB1")
    _, cab, _ = cliente.sign(url, http_method="POST", headers={"Content-Type": "application/json"})
    firma = lambda h: [p for p in h.split(", ") if p.startswith("oauth_signature=")][0]  # noqa: E731
    assert firma(propia) == firma(cab["Authorization"])


def test_formato_cgn():
    assert formatear_cuenta_cgn("24360301") == "2.4.36.03.01"
    assert formatear_cuenta_cgn("2.4.36.03.01") == "2.4.36.03.01"
    assert formatear_cuenta_cgn("51") == "5.1"


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_paginacion_y_conversion():
    paginas = [
        {"items": [{"fecha": "2026-11-05", "tipo": "VendBill", "comprobante": "F-1", "concepto": "Mantenimiento",
                    "tercero": "TALLER FICTICIO S.A.S", "cuenta": "51115501", "debe": "1000000", "haber": None}],
         "hasMore": True},
        {"items": [{"fecha": "2026-11-05", "tipo": "VendBill", "comprobante": "F-1", "concepto": "Mantenimiento",
                    "tercero": "TALLER FICTICIO S.A.S", "cuenta": "240101", "debe": None, "haber": "1000000"}],
         "hasMore": False},
    ]
    pedidos = []

    def abrir(req, timeout):
        pedidos.append(req)
        assert req.headers["Prefer"] == "transient"
        assert req.headers["Authorization"].startswith('OAuth realm="1234567_SB1"')
        return _Resp(json.dumps(paginas[len(pedidos) - 1]).encode())

    ns = NetSuite(CRED, abrir=abrir)
    movs = ns.movimientos(date(2026, 11, 1), date(2026, 11, 30))
    assert len(pedidos) == 2 and "offset=1000" in pedidos[1].full_url
    assert pedidos[0].full_url.startswith("https://1234567-sb1.suitetalk.api.netsuite.com/")
    assert json.loads(pedidos[0].data)["params"] == ["2026-11-01", "2026-11-30"]
    assert [m.cuenta for m in movs] == ["5.1.11.55.01", "2.4.01.01"]
    assert movs[0].debe == 1_000_000 and movs[1].haber == 1_000_000 and movs[0].tipo == "VendBill"


if __name__ == "__main__":
    for nombre, f in list(globals().items()):
        if nombre.startswith("test_"):
            f()
            print("OK", nombre)

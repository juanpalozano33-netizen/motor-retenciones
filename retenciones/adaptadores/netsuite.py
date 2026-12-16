"""Adaptador para NetSuite: lee el libro mayor con SuiteQL por REST.

Autenticación: Token-Based Authentication (OAuth 1.0, HMAC-SHA256), que es lo
que NetSuite exige para integraciones de servidor a servidor. Solo usa la
biblioteca estándar de Python.

Credenciales (nunca en el código ni en el chat; van en el archivo .env):
    NS_ACCOUNT_ID        p. ej. 1234567 o 1234567_SB1 (sandbox)
    NS_CONSUMER_KEY      de la integración creada en NetSuite
    NS_CONSUMER_SECRET
    NS_TOKEN_ID          del token de acceso del usuario o rol de solo lectura
    NS_TOKEN_SECRET

En NetSuite hay que:
1. Activar SuiteCloud > REST Web Services y Token-Based Authentication.
2. Crear un rol con permisos de solo lectura (Transactions, Lists > Accounts,
   Setup > REST Web Services, Log in using Access Tokens).
3. Crear la integración (Setup > Integration > Manage Integrations) y el token.

Los nombres de campos de SuiteQL pueden variar por cuenta: verificarlos en el
Records Catalog (Setup > Records Catalog) antes del primer uso.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
import urllib.parse
import urllib.request
from datetime import date, datetime

from ..modelos import Movimiento
from .base import AdaptadorContable

CONSULTA_MOVIMIENTOS = """
SELECT
    t.id                                   AS id_transaccion,
    t.trandate                             AS fecha,
    t.type                                 AS tipo,
    COALESCE(t.tranid, TO_CHAR(t.id))      AS comprobante,
    COALESCE(tl.memo, t.memo)              AS concepto,
    COALESCE(BUILTIN.DF(tl.entity), BUILTIN.DF(t.entity)) AS tercero,
    a.acctnumber                           AS cuenta,
    tal.debit                              AS debe,
    tal.credit                             AS haber
FROM transaction t
JOIN transactionline tl ON tl.transaction = t.id
JOIN transactionaccountingline tal
     ON tal.transaction = tl.transaction AND tal.transactionline = tl.id
JOIN account a ON a.id = tal.account
WHERE tal.posting = 'T'
  AND t.trandate BETWEEN TO_DATE(?, 'YYYY-MM-DD') AND TO_DATE(?, 'YYYY-MM-DD')
ORDER BY t.id, tl.id
"""

CONSULTA_CUENTAS = "SELECT acctnumber AS cuenta, acctname AS nombre FROM account"


def _enc(valor: str) -> str:
    """Codificación porcentual de RFC 5849."""
    return urllib.parse.quote(str(valor), safe="~-._")


def firmar_oauth1(metodo: str, url: str, credenciales: dict, nonce: str | None = None,
                  timestamp: str | None = None) -> str:
    """Devuelve el encabezado Authorization para NetSuite TBA (HMAC-SHA256)."""
    partes = urllib.parse.urlsplit(url)
    url_base = f"{partes.scheme}://{partes.netloc.lower()}{partes.path}"
    oauth = {
        "oauth_consumer_key": credenciales["consumer_key"],
        "oauth_token": credenciales["token_id"],
        "oauth_nonce": nonce or secrets.token_hex(10),
        "oauth_timestamp": timestamp or str(int(time.time())),
        "oauth_signature_method": "HMAC-SHA256",
        "oauth_version": "1.0",
    }
    parametros = list(urllib.parse.parse_qsl(partes.query)) + list(oauth.items())
    normalizados = "&".join(f"{k}={v}" for k, v in sorted((_enc(k), _enc(v)) for k, v in parametros))
    base = "&".join([metodo.upper(), _enc(url_base), _enc(normalizados)])
    clave = f"{_enc(credenciales['consumer_secret'])}&{_enc(credenciales['token_secret'])}"
    firma = base64.b64encode(hmac.new(clave.encode(), base.encode(), hashlib.sha256).digest()).decode()
    oauth["oauth_signature"] = firma
    realm = credenciales["account_id"].upper().replace("-", "_")
    campos = ", ".join(f'{k}="{_enc(v)}"' for k, v in oauth.items())
    return f'OAuth realm="{realm}", {campos}'


def formatear_cuenta_cgn(codigo: str) -> str:
    """'24360301' -> '2.4.36.03.01' (grupos 1-1-2-2-2 del catálogo CGN). Si ya trae puntos, no la toca."""
    codigo = (codigo or "").strip()
    if not codigo.isdigit():
        return codigo
    cortes, i, partes = [1, 1, 2, 2, 2, 2, 2], 0, []
    for n in cortes:
        if i >= len(codigo):
            break
        partes.append(codigo[i:i + n])
        i += n
    return ".".join(partes)


def _fecha(valor) -> date:
    for formato in ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y"):
        try:
            return datetime.strptime(str(valor)[:10], formato).date()
        except ValueError:
            continue
    raise ValueError(f"Fecha de NetSuite no reconocida: {valor!r}")


class NetSuite(AdaptadorContable):
    TAMANO_PAGINA = 1000

    def __init__(self, credenciales: dict | None = None, formato_cgn: bool = True, abrir=urllib.request.urlopen):
        self.cred = credenciales or {
            "account_id": os.environ["NS_ACCOUNT_ID"],
            "consumer_key": os.environ["NS_CONSUMER_KEY"],
            "consumer_secret": os.environ["NS_CONSUMER_SECRET"],
            "token_id": os.environ["NS_TOKEN_ID"],
            "token_secret": os.environ["NS_TOKEN_SECRET"],
        }
        host = self.cred["account_id"].lower().replace("_", "-")
        self.url = f"https://{host}.suitetalk.api.netsuite.com/services/rest/query/v1/suiteql"
        self.formato_cgn = formato_cgn
        self._abrir = abrir

    def consultar(self, q: str, params: list | None = None) -> list[dict]:
        """Ejecuta SuiteQL y recorre todas las páginas."""
        filas, offset = [], 0
        while True:
            url = f"{self.url}?limit={self.TAMANO_PAGINA}&offset={offset}"
            cuerpo = {"q": q}
            if params:
                cuerpo["params"] = params
            req = urllib.request.Request(url, data=json.dumps(cuerpo).encode(), method="POST", headers={
                "Authorization": firmar_oauth1("POST", url, self.cred),
                "Content-Type": "application/json",
                "Prefer": "transient",
            })
            with self._abrir(req, timeout=120) as r:
                pagina = json.loads(r.read().decode())
            filas.extend(pagina.get("items", []))
            if not pagina.get("hasMore"):
                return filas
            offset += self.TAMANO_PAGINA

    def _cuenta(self, codigo) -> str:
        return formatear_cuenta_cgn(str(codigo or "")) if self.formato_cgn else str(codigo or "")

    def movimientos(self, desde: date, hasta: date) -> list[Movimiento]:
        filas = self.consultar(CONSULTA_MOVIMIENTOS, [desde.isoformat(), hasta.isoformat()])
        return [Movimiento(
            cuenta=self._cuenta(f.get("cuenta")), fecha=_fecha(f["fecha"]), tipo=str(f.get("tipo", "")),
            comprobante=str(f.get("comprobante", "")), tercero=str(f.get("tercero") or ""),
            concepto=str(f.get("concepto") or ""), debe=float(f.get("debe") or 0), haber=float(f.get("haber") or 0),
        ) for f in filas]

    def nombres_cuentas(self) -> dict[str, str]:
        return {self._cuenta(f.get("cuenta")): str(f.get("nombre") or "")
                for f in self.consultar(CONSULTA_CUENTAS) if f.get("cuenta")}

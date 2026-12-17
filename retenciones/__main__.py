"""Uso:
python -m retenciones --auxiliar aux.xls --puc puc.xls \
    --cliente config/cliente.json --periodo 2026-11 --salida out/
python -m retenciones --fuente netsuite --cliente config/cliente.json --periodo 2026-11
"""

from __future__ import annotations

import argparse
import calendar
import json
import os
import urllib.request
from datetime import date
from pathlib import Path

from .adaptadores import ArchivoAuxiliarXls, NetSuite
from .formulario350 import casillas_350
from .informe import NOMBRES_350
from .informe import generar
from .motor import analizar

RAIZ = Path(__file__).resolve().parent.parent


def a_json(res, cas, fuente: str) -> dict:
    """Salida lista para n8n: una fila por tabla de datos."""
    base = {"cliente": res.cliente, "periodo": res.periodo}
    contar = lambda e: sum(1 for h in res.hallazgos if h.estado == e)  # noqa: E731
    return {
        "periodo": {**base, "fuente": fuente, "estado": "borrador", "total_renta": cas.get(130, 0),
                    "total_iva": cas.get(134, 0), "total_350": cas.get(138, 0),
                    "total_reteica": sum(h.contabilizada for h in res.hallazgos if h.impuesto == "ica"),
                    "omisiones": contar("OMISION"), "diferencias": contar("DIFERENCIA"),
                    "por_revisar": contar("REVISAR"), "avisos": " | ".join(res.avisos)},
        "hallazgos": [{**base, "comprobante": h.comprobante, "tercero": h.tercero, "persona": h.persona,
                       "impuesto": h.impuesto, "concepto": h.concepto, "cuenta": h.cuenta, "tarifa": h.tarifa,
                       "base": h.base, "contabilizada": h.contabilizada, "esperada": h.esperada,
                       "a_declarar": h.a_declarar, "estado": h.estado, "observacion": h.observacion,
                       "norma": h.norma, "resuelto": h.estado == "OK", "nota_contador": ""}
                      for h in res.hallazgos],
        "autorretenciones": [{**base, "nombre": x["nombre"], "base": x["base"], "tarifa": x["tarifa"], "valor": x["valor"]}
                             for x in res.autorretenciones],
        "casillas_350": [{**base, "casilla": k, "concepto": NOMBRES_350.get(k, ""), "valor": v}
                         for k, v in cas.items()],
    }


def enviar_n8n(url: str, datos: dict, abrir=urllib.request.urlopen) -> str:
    """Envía el resultado al webhook de n8n con el token del encabezado (variables N8N_TOKEN y N8N_TOKEN_HEADER)."""
    if not url.startswith("https://"):
        raise SystemExit("El webhook de n8n debe usar https://")
    token = os.environ.get("N8N_TOKEN")
    if not token:
        raise SystemExit("Falta la variable N8N_TOKEN (va en el archivo .env, nunca en el código)")
    req = urllib.request.Request(url, data=json.dumps(datos, ensure_ascii=False).encode("utf-8"), method="POST",
                                 headers={"Content-Type": "application/json",
                                          os.environ.get("N8N_TOKEN_HEADER", "X-Token"): token})
    with abrir(req, timeout=60) as r:
        return f"{r.status} {r.read().decode()[:100]}"


def main() -> None:
    p = argparse.ArgumentParser(description="Liquida y valida retenciones desde la contabilidad.")
    p.add_argument("--fuente", choices=["archivo", "netsuite"], default="archivo")
    p.add_argument("--auxiliar", help="Libro auxiliar .xls (fuente archivo)")
    p.add_argument("--puc")
    p.add_argument("--cliente", required=True)
    p.add_argument("--reglas", default=str(RAIZ / "config" / "reglas_2026.json"))
    p.add_argument("--periodo", required=True, help="AAAA-MM")
    p.add_argument("--base-nomina", type=float, default=0.0, help="Base de rentas de trabajo (casilla 77)")
    p.add_argument("--salida", default="out")
    p.add_argument("--balance", help="Balance de comprobación .xls para cruzar el auxiliar antes de generar el 350")
    p.add_argument("--presentado", help="JSON con las casillas del 350 ya presentado, para compararlas")
    p.add_argument("--enviar-n8n", metavar="URL", help="Webhook de n8n que recibe el resultado (token en N8N_TOKEN)")
    a = p.parse_args()

    anio, mes = map(int, a.periodo.split("-"))
    desde, hasta = date(anio, mes, 1), date(anio, mes, calendar.monthrange(anio, mes)[1])
    reglas = json.loads(Path(a.reglas).read_text(encoding="utf-8"))
    cfg = json.loads(Path(a.cliente).read_text(encoding="utf-8"))

    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass
    if a.fuente == "netsuite":
        fuente = NetSuite()
    else:
        if not a.auxiliar:
            p.error("--auxiliar es obligatorio con --fuente archivo")
        fuente = ArchivoAuxiliarXls(a.auxiliar, a.puc)
    res = analizar(fuente.movimientos(desde, hasta), fuente.nombres_cuentas(), reglas, cfg, a.periodo)
    cas = casillas_350(res, reglas, a.base_nomina)
    if a.base_nomina:
        res.avisos.insert(0, f"Casilla 77 (base rentas de trabajo) = {a.base_nomina:,.0f}: valor informado con --base-nomina; "
                             "no sale de los auxiliares. Soportarlo con el reporte de nómina del mes.")

    conciliacion = None
    if a.balance:
        from .adaptadores.balance_xls import leer_balance
        from .conciliacion import conciliar_cuentas, cruce_350, cruce_saldos, cuadre_balance
        bal = leer_balance(a.balance)
        cuentas = conciliar_cuentas(fuente.movimientos(desde, hasta), fuente.saldos(), bal) \
            if hasattr(fuente, "saldos") else []
        conciliacion = {"cuentas": cuentas, "cuadre": cuadre_balance(bal),
                        "cifras": cruce_350(res, cas, cfg, bal), "saldos": cruce_saldos(res, cas, reglas, cfg, bal)}
        malas = [c for c in cuentas if not c["observacion"].startswith("OK")]
        conciliacion["ok"] = not malas and not conciliacion["cuadre"] and \
            all(f["estado"] == "OK" for f in conciliacion["cifras"])
        print(f"Cruce auxiliar vs balance: {len(cuentas) - len(malas)} de {len(cuentas)} cuentas OK; "
              f"cuadre interno del balance: {'OK' if not conciliacion['cuadre'] else 'con diferencias'}")
        for f in conciliacion["cifras"]:
            print(f"  {f['estado']:8} {f['concepto']}")
        if not conciliacion["ok"]:
            print("ATENCIÓN: el auxiliar no cuadra con el balance; el formulario queda marcado como NO CONCILIADO.")

    salida = Path(a.salida)
    salida.mkdir(parents=True, exist_ok=True)
    ruta = salida / f"retenciones_{a.periodo}.xlsx"
    from datetime import date as _date
    from .vencimientos import oportunidad, vencimiento
    pres_json = json.loads(Path(a.presentado).read_text(encoding="utf-8")) if a.presentado else {}
    presentado = pres_json.get("casillas")
    venc = vencimiento(cfg.get("nit", ""), a.periodo)
    if venc:
        fp = _date.fromisoformat(pres_json["presentado"]) if pres_json.get("presentado") else None
        venc["estado"] = oportunidad(venc, fp)
        print(f"Vencimiento ({venc['tipo']}): {venc['fecha'].isoformat()} (último dígito {venc['digito']}) – {venc['estado']}")
        if venc["tipo"] != "oficial":
            res.avisos.insert(0, f"Fecha de vencimiento provisional ({venc['fecha'].isoformat()}): {venc['fuente']}")
    cfg = {**cfg, "vencimiento": venc}
    generar(res, cas, str(ruta), cfg, presentado, conciliacion)
    (salida / f"retenciones_{a.periodo}.json").write_text(
        json.dumps(a_json(res, cas, a.fuente), ensure_ascii=False, indent=1), encoding="utf-8")

    if a.enviar_n8n:
        print("n8n:", enviar_n8n(a.enviar_n8n, a_json(res, cas, a.fuente)))
    print(f"Casilla 130 renta: {cas.get(130, 0):,.0f}")
    print(f"Casilla 134 IVA:   {cas.get(134, 0):,.0f}")
    print(f"Casilla 138 total: {cas.get(138, 0):,.0f}")
    for e in ("OMISION", "DIFERENCIA", "REVISAR"):
        print(f"{e}: {sum(1 for h in res.hallazgos if h.estado == e)}")
    for aviso in res.avisos:
        print("AVISO:", aviso)
    print("Informe:", ruta)


if __name__ == "__main__":
    main()

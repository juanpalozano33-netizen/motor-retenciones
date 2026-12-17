"""Ejecución completa del motor para un cliente y periodo: la usan la línea de comandos y el servicio web."""

from __future__ import annotations

import calendar
import json
import os
import urllib.request
from datetime import date
from pathlib import Path

from .adaptadores import ArchivoAuxiliarXls, NetSuite
from .formulario350 import casillas_350
from .informe import NOMBRES_350, generar
from .motor import analizar
from .vencimientos import oportunidad, vencimiento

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
        "autorretenciones": [{**base, "nombre": x["nombre"], "base": x["base"], "tarifa": x["tarifa"],
                              "valor": x["valor"]} for x in res.autorretenciones],
        "casillas_350": [{**base, "casilla": k, "concepto": NOMBRES_350.get(k, ""), "valor": v}
                         for k, v in cas.items()],
    }


def enviar_n8n(url: str, datos: dict, abrir=urllib.request.urlopen) -> str:
    """Envía el resultado al webhook de n8n con el token del encabezado (N8N_TOKEN, N8N_TOKEN_HEADER)."""
    if not url.startswith("https://"):
        raise ValueError("El webhook de n8n debe usar https://")
    token = os.environ.get("N8N_TOKEN")
    if not token:
        raise ValueError("Falta la variable N8N_TOKEN (va en el archivo .env, nunca en el código)")
    req = urllib.request.Request(url, data=json.dumps(datos, ensure_ascii=False).encode("utf-8"), method="POST",
                                 headers={"Content-Type": "application/json",
                                          os.environ.get("N8N_TOKEN_HEADER", "X-Token"): token})
    with abrir(req, timeout=60) as r:
        return f"{r.status} {r.read().decode()[:100]}"


def _ruta(plantilla: str | None, periodo: str) -> str | None:
    return plantilla.format(periodo=periodo) if plantilla else None


def ejecutar(cfg: dict, periodo: str, *, fuente_tipo: str | None = None, auxiliar: str | None = None,
             puc: str | None = None, balance: str | None = None, presentado: str | None = None,
             base_nomina: float | None = None, salida: str = "out", enviar_url: str | None = None,
             reglas_ruta: str | None = None) -> dict:
    """Corre motor, cruce con balance, calendario e informe. Lo que no llega como argumento sale de
    cfg["fuente"] (rutas con {periodo}) y cfg["nomina"]["base_por_periodo"]."""
    f = cfg.get("fuente", {})
    fuente_tipo = fuente_tipo or f.get("tipo", "archivo")
    auxiliar = auxiliar or _ruta(f.get("auxiliar"), periodo)
    puc = puc or _ruta(f.get("puc"), periodo)
    balance = balance or _ruta(f.get("balance"), periodo)
    if base_nomina is None:
        base_nomina = float(cfg.get("nomina", {}).get("base_por_periodo", {}).get(periodo, 0))

    anio, mes = map(int, periodo.split("-"))
    desde, hasta = date(anio, mes, 1), date(anio, mes, calendar.monthrange(anio, mes)[1])
    reglas = json.loads(Path(reglas_ruta or RAIZ / "config" / f"reglas_{anio}.json").read_text(encoding="utf-8"))

    if fuente_tipo == "netsuite":
        fuente = NetSuite()
    else:
        if not auxiliar or not Path(auxiliar).exists():
            raise FileNotFoundError(f"No encuentro el libro auxiliar del periodo {periodo}: {auxiliar}")
        fuente = ArchivoAuxiliarXls(auxiliar, puc)
    movimientos = fuente.movimientos(desde, hasta)
    res = analizar(movimientos, fuente.nombres_cuentas(), reglas, cfg, periodo)
    cas = casillas_350(res, reglas, base_nomina)
    if base_nomina:
        res.avisos.insert(0, f"Casilla 77 (base rentas de trabajo) = {base_nomina:,.0f}: valor informado; "
                             "no sale de los auxiliares. Soportarlo con el reporte de nómina del mes.")
    else:
        res.avisos.insert(0, "Casilla 77 (base rentas de trabajo) sin valor: falta la base de nómina del mes.")

    conciliacion = None
    if balance:
        from .adaptadores.balance_xls import leer_balance
        from .conciliacion import conciliar_cuentas, cruce_350, cruce_saldos, cuadre_balance
        bal = leer_balance(balance)
        cuentas = conciliar_cuentas(movimientos, fuente.saldos(), bal) if hasattr(fuente, "saldos") else []
        conciliacion = {"cuentas": cuentas, "cuadre": cuadre_balance(bal),
                        "cifras": cruce_350(res, cas, cfg, bal), "saldos": cruce_saldos(res, cas, reglas, cfg, bal)}
        conciliacion["malas"] = [c for c in cuentas if not c["observacion"].startswith("OK")]
        conciliacion["sin_saldos"] = not cuentas
        if not cuentas:
            res.avisos.insert(0, "Cruce cuenta por cuenta no realizado: la fuente no entrega saldos del auxiliar "
                                 "(solo se cruzaron las cifras del 350 contra el balance).")
        conciliacion["ok"] = bool(cuentas) and not conciliacion["malas"] and not conciliacion["cuadre"] and \
            all(x["estado"] == "OK" for x in conciliacion["cifras"])

    pres_json = json.loads(Path(presentado).read_text(encoding="utf-8")) if presentado else {}
    venc = vencimiento(cfg.get("nit", ""), periodo)
    if venc:
        fp = date.fromisoformat(pres_json["presentado"]) if pres_json.get("presentado") else None
        venc["estado"] = oportunidad(venc, fp)
        if venc["tipo"] != "oficial":
            res.avisos.insert(0, f"Fecha de vencimiento provisional ({venc['fecha'].isoformat()}): {venc['fuente']}")

    carpeta = Path(salida)
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / f"retenciones_{periodo}.xlsx"
    generar(res, cas, str(ruta), {**cfg, "vencimiento": venc}, pres_json.get("casillas"), conciliacion)
    datos = a_json(res, cas, fuente_tipo)
    (carpeta / f"retenciones_{periodo}.json").write_text(json.dumps(datos, ensure_ascii=False, indent=1),
                                                         encoding="utf-8")
    envio = enviar_n8n(enviar_url, datos) if enviar_url else None

    contar = lambda e: sum(1 for h in res.hallazgos if h.estado == e)  # noqa: E731
    return {
        "cliente": res.cliente, "periodo": periodo,
        "conciliado": None if conciliacion is None else conciliacion["ok"],
        "cuentas_cruzadas": None if conciliacion is None else len(conciliacion["cuentas"]),
        "cuentas_con_diferencia": None if conciliacion is None else len(conciliacion["malas"]),
        "casilla_130": cas.get(130, 0), "casilla_134": cas.get(134, 0), "casilla_138": cas.get(138, 0),
        "omisiones": contar("OMISION"), "diferencias": contar("DIFERENCIA"), "por_revisar": contar("REVISAR"),
        "vencimiento": venc and {"fecha": venc["fecha"].isoformat(), "tipo": venc["tipo"], "estado": venc["estado"]},
        "avisos": res.avisos, "informe": str(ruta), "envio_n8n": envio,
        "cifras_balance": [] if conciliacion is None else
        [{"concepto": x["concepto"], "estado": x["estado"]} for x in conciliacion["cifras"]],
    }

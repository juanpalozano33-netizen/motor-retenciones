"""Cruce del libro auxiliar contra el balance de comprobación, antes de armar el 350.

1. Cuenta por cuenta (auxiliares): saldo inicial, débitos, créditos y saldo final del auxiliar
   contra el balance.
2. Cuentas de detalle del balance con movimiento que no aparecen en el auxiliar.
3. Cuadre interno del balance: saldo inicial ± movimientos = saldo final.
4. Cifras del 350 contra los saldos del balance (retenciones practicadas, reteIVA, reteICA,
   base de autorretención).
"""

from __future__ import annotations

from collections import defaultdict

from .modelos import Movimiento, Resultado

TOL = 1.0


def _naturaleza_debito(cuenta: str) -> bool:
    return cuenta[:1] in ("1", "5", "6", "7")


def _final(cuenta: str, inicial: float, debe: float, haber: float) -> float:
    return inicial + debe - haber if _naturaleza_debito(cuenta) else inicial + haber - debe


def _cuadra(inicial: float, debe: float, haber: float, final: float) -> bool:
    """Acepta naturaleza débito o crédito: hay cuentas débito dentro de clases crédito (devoluciones, orden)."""
    return abs(inicial + debe - haber - final) <= TOL or abs(inicial + haber - debe - final) <= TOL


def conciliar_cuentas(movs: list[Movimiento], saldos_aux: dict[str, dict], balance: dict[str, dict]) -> list[dict]:
    mov = defaultdict(lambda: [0.0, 0.0])
    for m in movs:
        mov[m.cuenta][0] += m.debe
        mov[m.cuenta][1] += m.haber
    filas = []
    for cuenta in sorted(set(saldos_aux) | set(mov)):
        a = saldos_aux.get(cuenta, {"nombre": "", "inicial": 0.0, "final": None})
        b = balance.get(cuenta)
        debe, haber = mov[cuenta]
        final_calc = _final(cuenta, a["inicial"], debe, haber)
        f = {"cuenta": cuenta, "nombre": a["nombre"] or (b or {}).get("nombre", ""),
             "inicial_aux": a["inicial"], "debe_aux": debe, "haber_aux": haber, "final_aux": final_calc,
             "inicial_bal": b and b["inicial"], "debe_bal": b and b["debe"], "haber_bal": b and b["haber"],
             "final_bal": b and b["final"], "observacion": ""}
        if b is None:
            vacia = abs(a["inicial"]) <= TOL and abs(debe) <= TOL and abs(haber) <= TOL
            f["observacion"] = "OK (sin saldo ni movimiento; el balance no la muestra)" if vacia else "No está en el balance"
        else:
            f["final_aux"] = b["final"] if _cuadra(a["inicial"], debe, haber, b["final"]) else final_calc
            dif = [n for n, x, y in (("saldo inicial", a["inicial"], b["inicial"]), ("débitos", debe, b["debe"]),
                                     ("créditos", haber, b["haber"])) if abs(x - y) > TOL]
            if not _cuadra(a["inicial"], debe, haber, b["final"]):
                dif.append("saldo final")
            if a["final"] is not None and not _cuadra(a["inicial"], debe, haber, a["final"]):
                dif.append("saldo final informado por el auxiliar")
            f["observacion"] = ("Diferencia en " + ", ".join(dif)) if dif else "OK"
        filas.append(f)
    hojas = [c for c in balance if not any(o.startswith(c + ".") for o in balance)]
    for c in sorted(hojas):
        b = balance[c]
        if c not in saldos_aux and (abs(b["debe"]) > TOL or abs(b["haber"]) > TOL):
            filas.append({"cuenta": c, "nombre": b["nombre"], "inicial_aux": None, "debe_aux": None, "haber_aux": None,
                          "final_aux": None, "inicial_bal": b["inicial"], "debe_bal": b["debe"],
                          "haber_bal": b["haber"], "final_bal": b["final"],
                          "observacion": "Con movimiento en el balance y sin auxiliar"})
    return filas


def cuadre_balance(balance: dict[str, dict]) -> list[dict]:
    """Cuentas del balance cuyo saldo final no resulta del inicial más movimientos."""
    malas = []
    for c, b in balance.items():
        if not _cuadra(b["inicial"], b["debe"], b["haber"], b["final"]):
            malas.append({"cuenta": c, "nombre": b["nombre"], **b})
    return malas


def _suma(balance, prefijos, campo):
    return sum(b[campo] for c, b in balance.items()
               if c.startswith(tuple(prefijos)) and not any(o.startswith(c + ".") for o in balance))


def cruce_350(res: Resultado, cas: dict[int, int], cfg: dict, balance: dict[str, dict]) -> list[dict]:
    """Cifras del formulario contra el balance. 'motor' = lo contabilizado que el motor tomó del auxiliar."""
    cuentas_renta = [c for c in cfg["cuentas_retencion"]] + cfg.get("cuentas_rentas_trabajo", [])
    practicada_motor = sum(h.contabilizada for h in res.hallazgos if h.impuesto == "renta")
    omisiones = sum(h.a_declarar for h in res.hallazgos if h.impuesto == "renta" and h.estado == "OMISION")
    ica_motor = sum(h.contabilizada for h in res.hallazgos if h.impuesto == "ica")
    filas = [
        {"concepto": "Retenciones de renta practicadas (créditos del mes en cuentas de retención)",
         "balance": _suma(balance, cuentas_renta, "haber"), "motor": practicada_motor,
         "formulario": None, "nota": "Lo contabilizado. El 350 suma además las omisiones."},
        {"concepto": "Retenciones de renta en el 350 sin autorretención",
         "balance": _suma(balance, cuentas_renta, "haber") + omisiones, "motor": None,
         "formulario": cas.get(130, 0) - sum(cas.get(a["casilla_retencion"], 0) for a in res.autorretenciones),
         "nota": f"Balance + omisiones ({omisiones:,.0f}); diferencias menores por redondeo a mil por casilla."},
        {"concepto": "ReteIVA (créditos del mes)", "balance": _suma(balance, [cfg["cuenta_reteiva"]], "haber"),
         "motor": sum(h.contabilizada for h in res.hallazgos if h.impuesto == "iva"),
         "formulario": cas.get(131, 0), "nota": ""},
        {"concepto": "ReteICA (créditos del mes)", "balance": _suma(balance, [cfg["cuenta_reteica"]], "haber"),
         "motor": ica_motor, "formulario": None, "nota": "Va a la declaración municipal, no al 350."},
    ]
    for a in res.autorretenciones:
        neto = sum(b["haber"] - b["debe"] for c, b in balance.items()
                   if c.startswith(tuple(a["cuentas_base"])) and not any(o.startswith(c + ".") for o in balance))
        filas.append({"concepto": f"Base {a['nombre']} (ingresos netos del mes)", "balance": neto,
                      "motor": a["base"], "formulario": cas.get(a["casilla_base"], 0), "nota": ""})
    for f in filas:
        valores = [v for v in (f["balance"], f["motor"]) if v is not None]
        cuadra = max(valores) - min(valores) <= TOL if len(valores) > 1 else True
        if f["formulario"] is not None:
            cuadra = cuadra and abs(f["formulario"] - f["balance"]) <= 1000 * 9
        f["estado"] = "OK" if cuadra else "REVISAR"
    return filas


def cruce_saldos(res: Resultado, cas: dict[int, int], reglas: dict, cfg: dict, balance: dict[str, dict]) -> list[dict]:
    """Saldo final de cada cuenta de retención contra lo que se declara en el 350 por ese concepto."""
    omision = defaultdict(float)
    for h in res.hallazgos:
        if h.impuesto == "renta" and h.estado == "OMISION":
            omision[h.concepto] += h.a_declarar
    grupos = defaultdict(lambda: {"cuentas": set(), "conceptos": set()})
    for cta, info in cfg["cuentas_retencion"].items():
        g = cta.rsplit(".", 1)[0]
        grupos[g]["cuentas"].add(cta)
        grupos[g]["conceptos"].add(info["concepto"])
    filas = []
    for g, d in sorted(grupos.items()):
        casillas = sorted({v for c in d["conceptos"] for k, v in reglas["conceptos"][c]["casillas"].items()
                           if k.startswith("ret_")})
        b = balance.get(g, {"nombre": g, "inicial": 0, "haber": 0, "final": 0})
        om = sum(omision[c] for c in d["conceptos"])
        filas.append({"cuenta": g, "nombre": b["nombre"], "saldo_inicial": b["inicial"], "causado_mes": b["haber"],
                      "saldo_final": b["final"], "omisiones": om, "casillas": ", ".join(map(str, casillas)),
                      "declarado": sum(cas.get(k, 0) for k in casillas)})
    extra = [(cfg["cuentas_rentas_trabajo"][0].rsplit(".", 1)[0], [93]),
             (cfg["cuenta_reteiva"].rsplit(".", 1)[0], [131])]
    for g, casillas in extra:
        b = balance.get(g, {"nombre": g, "inicial": 0, "haber": 0, "final": 0})
        filas.append({"cuenta": g, "nombre": b["nombre"], "saldo_inicial": b["inicial"], "causado_mes": b["haber"],
                      "saldo_final": b["final"], "omisiones": 0, "casillas": ", ".join(map(str, casillas)),
                      "declarado": sum(cas.get(k, 0) for k in casillas)})
    auto = sum(a["valor"] for a in res.autorretenciones)
    if auto:
        filas.append({"cuenta": "(sin cuenta)", "nombre": "Autorretenciones del mes", "saldo_inicial": 0,
                      "causado_mes": 0, "saldo_final": 0, "omisiones": 0,
                      "casillas": ", ".join(str(a["casilla_retencion"]) for a in res.autorretenciones),
                      "declarado": sum(cas.get(a["casilla_retencion"], 0) for a in res.autorretenciones)})
    for f in filas:
        f["diferencia"] = f["declarado"] - (f["saldo_final"] + f["omisiones"])
        if abs(f["diferencia"]) < 1000:
            f["estado"], f["explicacion"] = "OK", "Cuadra (diferencia por redondeo a mil)"
        elif f["cuenta"] == "(sin cuenta)":
            f["estado"], f["explicacion"] = "REVISAR", "La autorretención no está causada en el mes; se registra al pagar"
        elif abs(f["saldo_inicial"]) > TOL and abs(f["declarado"] - f["causado_mes"]) < 1000:
            f["estado"] = "REVISAR"
            f["explicacion"] = f"Lo del mes cuadra; el saldo inicial de {f['saldo_inicial']:,.0f} sigue sin depurar"
        else:
            f["estado"], f["explicacion"] = "REVISAR", "Saldo final no explicado por el 350"
    otros = [c for c in balance if c.startswith("2.4.36.90") and not any(o.startswith(c + ".") for o in balance)]
    for c in otros:
        b = balance[c]
        if abs(b["final"]) > TOL:
            filas.append({"cuenta": c, "nombre": b["nombre"], "saldo_inicial": b["inicial"], "causado_mes": b["haber"],
                          "saldo_final": b["final"], "omisiones": 0, "casillas": "", "declarado": 0,
                          "diferencia": -b["final"], "estado": "REVISAR",
                          "explicacion": "Saldo pendiente en la cuenta puente de pagos a la DIAN"})
    return filas

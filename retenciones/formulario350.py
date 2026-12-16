"""Arma las casillas del Formulario 350 a partir de los hallazgos."""

from __future__ import annotations

from collections import defaultdict

from .modelos import Resultado


def casillas_350(res: Resultado, reglas: dict, base_rentas_trabajo: float = 0.0) -> dict[int, float]:
    c: dict[int, float] = defaultdict(float)
    for h in res.hallazgos:
        if h.impuesto == "iva":
            if h.estado != "REVISAR":
                c[reglas["reteiva"]["casilla"]] += h.a_declarar
            continue
        if h.impuesto != "renta":
            continue
        cas = reglas["conceptos"][h.concepto]["casillas"]
        sufijo = "pj" if h.persona == "Jurídica" and f"ret_pj" in cas else "pn"
        if h.estado == "REVISAR" or h.a_declarar == 0:
            continue
        if h.base:
            c[cas[f"base_{sufijo}"]] += h.base
        c[cas[f"ret_{sufijo}"]] += h.a_declarar
    if base_rentas_trabajo:
        c[reglas["conceptos"]["rentas_trabajo"]["casillas"]["base_pn"]] = base_rentas_trabajo

    # Las retenciones en REVISAR que sí se practicaron se declaran igual.
    for h in res.hallazgos:
        if h.estado == "REVISAR" and h.contabilizada and h.impuesto == "renta":
            cas = reglas["conceptos"][h.concepto]["casillas"]
            c[cas["base_pn"]] += h.base or 0
            c[cas["ret_pn"]] += h.contabilizada

    f = reglas["formulario350"]
    casillas_ret = {v for con in reglas["conceptos"].values() for k, v in con["casillas"].items() if k.startswith("ret_")}
    ret_renta = [v for k, v in c.items() if k in casillas_ret]
    c[f["total_renta"]] = sum(ret_renta)
    c[f["total_iva"]] = c[reglas["reteiva"]["casilla"]]
    c[f["total"]] = c[f["total_renta"]] + c[f["total_iva"]]
    c[f["sanciones"]] = 0
    c[f["total_mas_sanciones"]] = c[f["total"]]
    return {k: round(v) for k, v in sorted(c.items())}

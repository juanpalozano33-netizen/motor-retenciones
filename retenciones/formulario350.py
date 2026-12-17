"""Arma las casillas del Formulario 350 a partir de los hallazgos y las autorretenciones."""

from __future__ import annotations

from collections import defaultdict

from .modelos import Resultado


def _redondear(valor: float, multiplo: int) -> int:
    """Art. 577 E.T.: al múltiplo de mil más cercano (la mitad sube)."""
    return int((valor + multiplo / 2) // multiplo * multiplo) if multiplo else round(valor)


def casillas_exactas(res: Resultado, reglas: dict, base_rentas_trabajo: float = 0.0) -> dict[int, float]:
    """Valores sin redondear de las casillas de base y retención."""
    c: dict[int, float] = defaultdict(float)
    for h in res.hallazgos:
        if h.impuesto == "iva":
            if h.estado != "REVISAR":
                c[reglas["reteiva"]["casilla"]] += h.a_declarar
            continue
        if h.impuesto != "renta":
            continue
        cas = reglas["conceptos"][h.concepto]["casillas"]
        if h.estado == "REVISAR":
            if h.contabilizada:  # se practicó: se declara aunque la tarifa esté por revisar
                c[cas["base_pn"]] += h.base or 0
                c[cas["ret_pn"]] += h.contabilizada
            continue
        if h.a_declarar == 0:
            continue
        sufijo = "pj" if h.persona == "Jurídica" and "ret_pj" in cas else "pn"
        if h.base:
            c[cas[f"base_{sufijo}"]] += h.base
        c[cas[f"ret_{sufijo}"]] += h.a_declarar
    if base_rentas_trabajo:
        c[reglas["conceptos"]["rentas_trabajo"]["casillas"]["base_pn"]] = base_rentas_trabajo
    for a in res.autorretenciones:
        c[a["casilla_base"]] += a["base"]
        c[a["casilla_retencion"]] += a["valor"]
    return dict(c)


def casillas_350(res: Resultado, reglas: dict, base_rentas_trabajo: float = 0.0) -> dict[int, int]:
    """Casillas redondeadas como se presentan; los totales suman las casillas ya redondeadas."""
    f = reglas["formulario350"]
    m = f.get("redondeo", 1000)
    c = {k: _redondear(v, m) for k, v in casillas_exactas(res, reglas, base_rentas_trabajo).items()}
    casillas_ret = {v for con in reglas["conceptos"].values() for k, v in con["casillas"].items() if k.startswith("ret_")}
    casillas_ret |= {a["casilla_retencion"] for a in res.autorretenciones}
    c.setdefault(129, 0)
    c[f["total_renta"]] = sum(v for k, v in c.items() if k in casillas_ret) - c[129]
    c.setdefault(132, 0)
    c.setdefault(133, 0)
    c[f["total_iva"]] = c.get(reglas["reteiva"]["casilla"], 0) + c[132] - c[133]
    c.setdefault(135, 0)
    c[f["total"]] = c[f["total_renta"]] + c[f["total_iva"]] + c[135]
    c[f["sanciones"]] = 0
    c[f["total_mas_sanciones"]] = c[f["total"]] + c[f["sanciones"]]
    return dict(sorted(c.items()))

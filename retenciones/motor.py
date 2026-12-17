"""Motor de liquidación y validación de retenciones.

Recibe los movimientos del periodo (de cualquier adaptador), las reglas
tributarias del año y la configuración contable del cliente, y devuelve
un Hallazgo por cada retención practicada u omitida.
"""

from __future__ import annotations

import re
from collections import defaultdict
from datetime import date

from .modelos import Hallazgo, Movimiento, Resultado

TOLERANCIA = 1  # pesos de redondeo


# ---------- utilidades ----------

def _patron_juridica(cfg: dict) -> re.Pattern:
    partes = [re.escape(t) for t in cfg.get("persona_juridica_si_contiene", [])]
    return re.compile(r"(?<![A-ZÁÉÍÓÚÑ])(" + "|".join(partes) + r")(?![A-ZÁÉÍÓÚÑ])")


def clasificar_persona(tercero: str, cfg: dict, patron: re.Pattern) -> str:
    forzada = cfg.get("personas_forzadas", {}).get(tercero)
    if forzada:
        return forzada
    return "Jurídica" if patron.search(tercero.upper()) else "Natural"


def bases_vigentes(reglas: dict, fecha: date) -> dict:
    for v in reglas["bases_por_vigencia"]:
        if date.fromisoformat(v["desde"]) <= fecha <= date.fromisoformat(v["hasta"]):
            return v
    raise ValueError(f"No hay bases de retención configuradas para {fecha}")


def umbral(reglas: dict, concepto: str, fecha: date) -> float:
    tipo = reglas["conceptos"][concepto]["base"]
    if tipo == "ninguna":
        return 0.0
    vig = bases_vigentes(reglas, fecha)
    return vig[f"{tipo}_uvt"] * reglas["uvt"]


_COMPRAS = re.compile(r"DOTACI|PAPELER|SUMINISTRO|ELEMENTO|MATERIAL|REPUESTO|INSUMO|COMBUSTIBLE|INVENTARIO")
_ASEO_VIG = re.compile(r"VIGILANCIA|SEGURIDAD|ASEO")
_ARRIENDO = re.compile(r"ARRENDAMIENTO|ALQUILER")
_ESP = re.compile(r"E\.?\s?S\.?\s?P\b")
_HONOR = re.compile(r"HONORARIO|ASESOR")


def inferir_concepto(lineas: list[Movimiento], nombres: dict[str, str]) -> str:
    """Concepto de un comprobante sin retención, según las cuentas que debita."""
    debitos = [m for m in lineas if m.debe > 0]
    textos = " ".join(nombres.get(m.cuenta, "") for m in debitos).upper()
    if any(m.cuenta.startswith("1.5") for m in debitos) or _COMPRAS.search(textos):
        return "compras"
    if _ASEO_VIG.search(textos):
        return "aseo_vigilancia"
    if _ARRIENDO.search(textos):
        return "arrendamiento_muebles"
    if _HONOR.search(textos):
        return "honorarios"
    if "SERVICIO" in textos or "MANTENIMIENTO" in textos:
        return "servicios"
    concepto = " ".join(m.concepto for m in lineas).upper()
    return "compras" if ("COMPRA" in concepto or "SUMINISTRO" in concepto) else "servicios"


# ---------- motor ----------

def analizar(movimientos: list[Movimiento], nombres: dict[str, str], reglas: dict, cfg: dict,
             periodo: str) -> Resultado:
    res = Resultado(cliente=cfg["cliente"], periodo=periodo)
    patron = _patron_juridica(cfg)
    uvt = reglas["uvt"]
    t_iva = reglas["reteiva"]["tarifa"]
    t_ica = cfg["tarifa_reteica"]
    cuentas_ret = cfg["cuentas_retencion"]

    grupos: dict[tuple, list[Movimiento]] = defaultdict(list)
    for m in movimientos:
        grupos[m.clave].append(m)

    contratistas_383 = []

    for (tipo, comp), lineas in sorted(grupos.items()):
        # 1. Rentas de trabajo: se toman tal como están contabilizadas.
        for m in lineas:
            if m.cuenta in cfg["cuentas_rentas_trabajo"] and m.haber > 0:
                res.hallazgos.append(Hallazgo(
                    f"{tipo} {comp}", m.tercero, "Natural", "renta", "rentas_trabajo", m.cuenta,
                    None, None, m.haber, None, "OK", "Base: tomar de la nómina.",
                    reglas["conceptos"]["rentas_trabajo"]["norma"]))

        # 2. Solo causaciones de cuentas por pagar.
        if tipo not in cfg["tipos_causacion"]:
            continue
        if not any(m.haber > 0 and m.cuenta.startswith(tuple(cfg["cuentas_por_pagar"])) for m in lineas):
            continue

        etiqueta = f"{tipo} {comp}"
        tercero = max((m.tercero for m in lineas), key=lambda t: sum(1 for x in lineas if x.tercero == t))
        persona = clasificar_persona(tercero, cfg, patron)
        fecha = min(m.fecha for m in lineas)

        iva_cta = sum(m.debe for m in lineas if m.cuenta in cfg["cuentas_iva_mayor_valor"])
        reteiva = sum(m.haber for m in lineas if m.cuenta == cfg["cuenta_reteiva"])
        reteica = sum(m.haber for m in lineas if m.cuenta == cfg["cuenta_reteica"])
        iva = iva_cta if iva_cta else round(reteiva / t_iva) if reteiva else 0.0
        base = sum(m.debe for m in lineas) - iva

        def aiu() -> float:
            return round(iva / 0.19) if iva else round(base * reglas["conceptos"]["aseo_vigilancia"]["aiu_minimo"])

        practicadas = [m for m in lineas if m.cuenta in cuentas_ret and m.haber > 0]
        conceptos_comp = set()

        # 3. Retenciones de renta practicadas.
        for m in practicadas:
            info = cuentas_ret[m.cuenta]
            c, tarifa = info["concepto"], info["tarifa"]
            conceptos_comp.add(c)
            b = aiu() if c == "aseo_vigilancia" else base
            esperada = round(b * tarifa)
            estado, obs = ("OK", "") if abs(m.haber - esperada) <= TOLERANCIA else ("DIFERENCIA", "La retención no coincide con base × tarifa.")
            if c == "honorarios" and persona == "Jurídica" and tarifa < reglas["conceptos"]["honorarios"]["tarifa_juridica"]:
                estado, obs = "DIFERENCIA", "Honorarios a persona jurídica van al 11 %."
            if persona == "Natural" and c in ("honorarios", "servicios"):
                estado, obs = "REVISAR", reglas["art383"]["norma"]
            res.hallazgos.append(Hallazgo(etiqueta, tercero, persona, "renta", c, m.cuenta, tarifa, b,
                                          m.haber, esperada, estado, obs, reglas["conceptos"][c]["norma"]))

        # 4. Comprobantes sin retención de renta: posible omisión.
        if not practicadas:
            c = inferir_concepto(lineas, nombres)
            conceptos_comp.add(c)
            b = aiu() if c == "aseo_vigilancia" else base
            minimo = umbral(reglas, c, fecha)
            textos = " ".join(nombres.get(m.cuenta, "") for m in lineas).upper()
            autorret = tercero in cfg.get("autorretenedores", []) or _ESP.search(tercero.upper())
            if persona == "Natural" and c in ("honorarios", "servicios"):
                contratistas_383.append((tercero, base))
            elif base >= minimo and base > 0 and any(t in tercero.upper() for t in cfg.get("posible_no_contribuyente_si_contiene", [])):
                res.hallazgos.append(Hallazgo(
                    etiqueta, tercero, persona, "renta", c, "", None, b, 0.0, None, "REVISAR",
                    "Posible entidad no contribuyente o del régimen especial: confirmar en el RUT antes de exigir retención.",
                    "Arts. 22, 23 y 19 E.T."))
            elif base >= minimo and base > 0 and autorret:
                res.hallazgos.append(Hallazgo(
                    etiqueta, tercero, persona, "renta", c, "", None, b, 0.0, None, "REVISAR",
                    "Empresa de servicios públicos o autorretenedor: confirmar en el RUT (responsabilidad 15) que no procede retención.",
                    "Art. 1.2.6.6 y ss. DUR 1625 de 2016 (autorretención)"))
            elif base >= minimo and base > 0 and "COMBUSTIBLE" in textos:
                res.hallazgos.append(Hallazgo(
                    etiqueta, tercero, persona, "renta", c, "", 0.001, b, 0.0, round(b * 0.001), "REVISAR",
                    "Combustibles: tarifa especial de 0,1 % si el proveedor es distribuidor minorista; confirmar.",
                    "Retención en compra de combustibles derivados del petróleo"))
            elif base >= minimo and base > 0:
                tarifa = reglas["conceptos"][c]["tarifa_omision"]
                res.hallazgos.append(Hallazgo(
                    etiqueta, tercero, persona, "renta", c, "", tarifa, b, 0.0, round(b * tarifa), "OMISION",
                    f"Pago de {base:,.0f} supera la base mínima de {minimo:,.0f} y no tiene retención.",
                    reglas["conceptos"][c]["norma"] + "; art. 370 E.T."))

        es_servicio = not conceptos_comp <= {"compras"}
        minimo_iva = umbral(reglas, "servicios" if es_servicio else "compras", fecha)

        # 5. ReteIVA.
        if reteiva:
            esperada = round(iva * t_iva)
            estado = "OK" if abs(reteiva - esperada) <= TOLERANCIA else "DIFERENCIA"
            res.hallazgos.append(Hallazgo(etiqueta, tercero, persona, "iva", "reteiva", cfg["cuenta_reteiva"],
                                          t_iva, iva, reteiva, esperada, estado, "Base = IVA de la factura.",
                                          reglas["reteiva"]["norma"]))
        elif iva_cta and base >= minimo_iva:
            res.hallazgos.append(Hallazgo(etiqueta, tercero, persona, "iva", "reteiva", "", t_iva, iva, 0.0,
                                          round(iva * t_iva), "REVISAR",
                                          "IVA sin reteIVA: correcto solo si el proveedor es agente de retención de IVA.",
                                          reglas["reteiva"]["excepcion"]))

        # 6. ReteICA.
        aseo_practicada = any(cuentas_ret[m.cuenta]["concepto"] == "aseo_vigilancia" for m in practicadas)
        esp = bool(_ESP.search(tercero.upper()))
        base_ica = aiu() if aseo_practicada or ("aseo_vigilancia" in conceptos_comp and not esp) else base
        esperada_ica = round(base_ica * t_ica)
        if reteica:
            estado = "OK" if abs(reteica - esperada_ica) <= TOLERANCIA else "DIFERENCIA"
            res.hallazgos.append(Hallazgo(etiqueta, tercero, persona, "ica", "reteica", cfg["cuenta_reteica"],
                                          t_ica, base_ica, reteica, esperada_ica, estado, cfg["tarifa_reteica_nota"],
                                          f"Acuerdo municipal de {cfg['municipio_ica']}"))
        elif base > 0:
            res.hallazgos.append(Hallazgo(etiqueta, tercero, persona, "ica", "reteica", "", t_ica, base_ica, 0.0,
                                          esperada_ica, "REVISAR",
                                          "Sin reteICA: verificar si la actividad o el proveedor están exentos.",
                                          f"Acuerdo municipal de {cfg['municipio_ica']}"))

    # 7. Autorretenciones (solo si el RUT del cliente lo marca como autorretenedor).
    if cfg.get("rut", {}).get("autorretenedor"):
        for a in cfg.get("autorretenciones", []):
            prefijos = tuple(a["cuentas_base"])
            base = sum(m.haber - m.debe for m in movimientos if m.cuenta.startswith(prefijos))
            res.autorretenciones.append({**a, "base": base, "valor": base * a["tarifa"]})
            if not a.get("tarifa_confirmada"):
                res.avisos.append(f"Tarifa de {a['nombre']} ({a['tarifa']:.2%}) sin confirmar: "
                                  f"{a.get('nota', 'verificar con la actividad económica del RUT')}.")

    if contratistas_383:
        res.avisos.append(
            f"{len({t for t, _ in contratistas_383})} contratistas personas naturales ({len(contratistas_383)} causaciones) "
            f"sin retención de renta, por pagos de {sum(b for _, b in contratistas_383):,.0f}. Verificar la depuración del art. 383 E.T. "
            f"(retiene desde {reglas['art383']['umbral_uvt']} UVT = {reglas['art383']['umbral_uvt'] * uvt:,.0f}).")
    return res

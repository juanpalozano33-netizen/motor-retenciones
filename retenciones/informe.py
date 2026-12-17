"""Informe al cliente en Excel: formulario 350, reteICA, hallazgos y avisos."""

from __future__ import annotations

from collections import defaultdict

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .modelos import Resultado

NOMBRES_350 = {
    29: "Honorarios PJ – base", 31: "Servicios PJ – base", 33: "Arrendamientos PJ – base", 36: "Compras PJ – base",
    42: "Honorarios PJ – retención", 44: "Servicios PJ – retención", 46: "Arrendamientos PJ – retención",
    49: "Compras PJ – retención", 77: "Rentas de trabajo – base", 79: "Honorarios PN – base",
    81: "Servicios PN – base", 83: "Arrendamientos PN – base", 86: "Compras PN – base",
    93: "Rentas de trabajo – retención", 95: "Honorarios PN – retención", 97: "Servicios PN – retención",
    99: "Arrendamientos PN – retención", 102: "Compras PN – retención",
    130: "Total retenciones renta", 131: "ReteIVA a responsables", 134: "Total retenciones IVA",
    136: "Total retenciones", 137: "Sanciones", 138: "Total a pagar",
}
COLOR = {"OK": "E2F0D9", "OMISION": "F8CBAD", "DIFERENCIA": "FCE4D6", "REVISAR": "FFF2CC"}
NEGRITA = Font(bold=True)
PESOS = '#,##0;[Red]-#,##0'


def _ancho(ws, anchos):
    for i, a in enumerate(anchos, 1):
        ws.column_dimensions[get_column_letter(i)].width = a


# Filas del formulario 350: (concepto, base PJ, ret PJ, base PN, ret PN). None = celda sombreada.
FILAS_RENTA = [
    ("Rentas de trabajo", None, None, 77, 93),
    ("Rentas de pensiones", None, None, 78, 94),
    ("Honorarios", 29, 42, 79, 95),
    ("Comisiones", 30, 43, 80, 96),
    ("Servicios", 31, 44, 81, 97),
    ("Rendimientos financieros e intereses", 32, 45, 82, 98),
    ("Arrendamientos (muebles e inmuebles)", 33, 46, 83, 99),
    ("Regalías y explotación de la propiedad intelectual", 34, 47, 84, 100),
    ("Dividendos y participaciones", 35, 48, 85, 101),
    ("Compras", 36, 49, 86, 102),
    ("Transacciones con tarjetas débito y crédito", 37, 50, 87, 103),
    ("Contratos de construcción", 38, 51, 88, 104),
    ("Enajenación de activos fijos de personas naturales", None, None, 89, 105),
    ("Loterías, rifas, apuestas y similares", 39, 52, 90, 106),
    ("Hidrocarburos, carbón y demás productos mineros", 40, 53, 91, 107),
    ("Otros pagos sujetos a retención", 41, 54, 92, 108),
    ("Pagos al exterior a países sin convenio", 55, 57, 109, 111),
    ("Pagos al exterior a países con convenio vigente", 56, 58, 110, 112),
]
FILAS_AUTO = [
    ("Contribuyentes exonerados de aportes (art. 114-1 E.T.)", 59, 68, None, None),
    ("Ventas", 60, 69, 113, 121),
    ("Honorarios", 61, 70, 114, 122),
    ("Comisiones", 62, 71, 115, 123),
    ("Servicios", 63, 72, 116, 124),
    ("Rendimientos financieros", 64, 73, 117, 125),
    ("Pagos mensuales provisionales de carácter voluntario (hidrocarburos)", 65, 74, 118, 126),
    ("Exportación de hidrocarburos, carbón y demás productos mineros", 66, 75, 119, 127),
    ("Otros conceptos", 67, 76, 120, 128),
]
FILAS_TOTALES = [
    (129, "Menos retenciones practicadas en exceso o indebidas"),
    (130, "Total retenciones renta y complementario"),
    (131, "IVA: a responsables del impuesto sobre las ventas"),
    (132, "IVA: practicadas por servicios a no residentes"),
    (133, "IVA: menos retenciones practicadas en exceso o indebidas"),
    (134, "Total retenciones IVA"),
    (135, "Retenciones impuesto de timbre nacional"),
    (136, "Total retenciones"),
    (137, "Sanciones"),
    (138, "Total retenciones más sanciones"),
]
GRIS = PatternFill("solid", fgColor="D9D9D9")
AZUL = PatternFill("solid", fgColor="DDEBF7")
BORDE = Border(*(Side(style="thin", color="999999"),) * 4)


def _hoja_formulario(wb, res: Resultado, cas: dict[int, int], cfg: dict, presentado: dict | None):
    ws = wb.active
    ws.title = "Formulario 350"
    anio, mes = res.periodo.split("-")
    ws.append(["Declaración de retenciones en la fuente – Formulario 350 (borrador del motor)"])
    ws["A1"].font = Font(bold=True, size=13)
    ws.append(["1. Año", anio, "3. Período", mes, "5. NIT", cfg.get("nit", ""), "11. Razón social", res.cliente])
    tarifa = next((a["tarifa"] for a in res.autorretenciones if a["casilla_base"] == 59), None)
    ws.append(["27. Actividad económica (art. 114-1)", cfg.get("actividad_principal", ""),
               "28. Tarifa", f"{tarifa * 100:.2f}".rstrip("0").rstrip(".") if tarifa is not None else ""])
    v = cfg.get("vencimiento")
    if v:
        ws.append(["Fecha límite", v["fecha"].isoformat(), "Último dígito NIT", v["digito"], "Calendario", v["tipo"],
                   "Estado", v.get("estado", "")])
    ws.append([])
    cab = ["Concepto", "Cas.", "Base PJ", "Cas.", "Retención PJ", "Cas.", "Base PN", "Cas.", "Retención PN"]

    def bloque(titulo, filas):
        ws.append([titulo])
        ws.cell(ws.max_row, 1).font = NEGRITA
        ws.cell(ws.max_row, 1).fill = AZUL
        ws.append(cab)
        for c in ws[ws.max_row]:
            c.font = NEGRITA
            c.border = BORDE
        for nombre, *casillas in filas:
            fila = [nombre]
            for k in casillas:
                fila += ["", None] if k is None else [k, cas.get(k, 0)]
            ws.append(fila)
            r = ws.max_row
            for col, k in zip((2, 4, 6, 8), casillas):
                for cc in (col, col + 1):
                    ws.cell(r, cc).border = BORDE
                    if k is None:
                        ws.cell(r, cc).fill = GRIS
                ws.cell(r, col + 1).number_format = PESOS
            ws.cell(r, 1).border = BORDE
        ws.append([])

    bloque("Retenciones a título de renta", FILAS_RENTA)
    bloque("Autorretenciones", FILAS_AUTO)
    ws.append(["Totales", "Cas.", "Valor"] + (["Presentado", "Diferencia"] if presentado else []))
    for c in ws[ws.max_row]:
        c.font = NEGRITA
    for k, nombre in FILAS_TOTALES:
        fila = [nombre, k, cas.get(k, 0)]
        if presentado:
            p = presentado.get(str(k), 0)
            fila += [p, cas.get(k, 0) - p]
        ws.append(fila)
        r = ws.max_row
        for col in range(3, 6):
            ws.cell(r, col).number_format = PESOS
        if k in (130, 134, 136, 138):
            for c in ws[r]:
                c.font = NEGRITA
    ws.append([])
    ws.append(["Valores aproximados al múltiplo de mil más cercano (art. 577 E.T.); los totales suman las casillas redondeadas."])
    if 77 not in cas:
        ws.append(["Casilla 77 (base rentas de trabajo): tomar de la nómina con --base-nomina."])
    _ancho(ws, [52, 6, 17, 6, 16, 6, 17, 6, 16])
    ws.freeze_panes = "A6"


def _hoja_comparacion(wb, cas: dict[int, int], presentado: dict):
    ws = wb.create_sheet("Comparación con presentado")
    ws.append(["Casilla", "Motor", "Presentado", "Diferencia"])
    for c in ws[1]:
        c.font = NEGRITA
    for k in sorted(set(cas) | {int(x) for x in presentado}):
        m, p = cas.get(k, 0), presentado.get(str(k), 0)
        if m == 0 and p == 0:
            continue
        ws.append([k, m, p, m - p])
        for col in (2, 3, 4):
            ws.cell(ws.max_row, col).number_format = PESOS
        if m != p:
            ws.cell(ws.max_row, 4).fill = PatternFill("solid", fgColor=COLOR["DIFERENCIA"])
    _ancho(ws, [9, 17, 17, 15])


def _hoja_conciliacion(wb, conc: dict):
    ws = wb.create_sheet("Cruce con balance")
    ws.append(["1. Cifras del 350 contra el balance"])
    ws.cell(1, 1).font = Font(bold=True, size=12)
    ws.append(["Concepto", "Balance", "Motor (auxiliar)", "Formulario", "Estado", "Nota"])
    for c in ws[ws.max_row]:
        c.font = NEGRITA
    for f in conc["cifras"]:
        ws.append([f["concepto"], f["balance"], f["motor"], f["formulario"], f["estado"], f["nota"]])
        for col in (2, 3, 4):
            ws.cell(ws.max_row, col).number_format = PESOS
        ws.cell(ws.max_row, 5).fill = PatternFill("solid", fgColor=COLOR["OK" if f["estado"] == "OK" else "REVISAR"])
    ws.append([])
    ws.append(["2. Saldo final de las cuentas de retención contra el 350"])
    ws.cell(ws.max_row, 1).font = Font(bold=True, size=12)
    ws.append(["Cuenta", "Nombre", "Saldo inicial", "Causado en el mes", "Saldo final", "Omisiones",
               "Casillas", "Declarado", "Diferencia", "Estado", "Explicación"])
    for c in ws[ws.max_row]:
        c.font = NEGRITA
    for f in conc["saldos"]:
        ws.append([f["cuenta"], f["nombre"], f["saldo_inicial"], f["causado_mes"], f["saldo_final"], f["omisiones"],
                   f["casillas"], f["declarado"], f["diferencia"], f["estado"], f["explicacion"]])
        for col in (3, 4, 5, 6, 8, 9):
            ws.cell(ws.max_row, col).number_format = PESOS
        ws.cell(ws.max_row, 10).fill = PatternFill("solid", fgColor=COLOR["OK" if f["estado"] == "OK" else "REVISAR"])
    ws.append([])
    cuentas = conc["cuentas"]
    ok = sum(1 for c in cuentas if c["observacion"].startswith("OK"))
    ws.append([f"3. Auxiliar contra balance, cuenta por cuenta: {ok} de {len(cuentas)} cuentas cuadran "
               f"(saldo inicial, débitos, créditos y saldo final). Cuadre interno del balance: "
               f"{'OK' if not conc['cuadre'] else str(len(conc['cuadre'])) + ' cuentas con diferencia'}."])
    ws.cell(ws.max_row, 1).font = Font(bold=True, size=12)
    _ancho(ws, [50, 34, 16, 16, 16, 13, 10, 16, 14, 10, 55])

    ws = wb.create_sheet("Auxiliar vs balance")
    ws.append(["Cuenta", "Nombre", "S. inicial aux.", "S. inicial bal.", "Débitos aux.", "Débitos bal.",
               "Créditos aux.", "Créditos bal.", "S. final aux.", "S. final bal.", "Resultado"])
    for c in ws[1]:
        c.font = NEGRITA
    for c in sorted(cuentas, key=lambda x: (x["observacion"].startswith("OK"), x["cuenta"])):
        ws.append([c["cuenta"], c["nombre"], c["inicial_aux"], c["inicial_bal"], c["debe_aux"], c["debe_bal"],
                   c["haber_aux"], c["haber_bal"], c["final_aux"], c["final_bal"], c["observacion"]])
        for col in range(3, 11):
            ws.cell(ws.max_row, col).number_format = PESOS
        if not c["observacion"].startswith("OK"):
            ws.cell(ws.max_row, 11).fill = PatternFill("solid", fgColor=COLOR["DIFERENCIA"])
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    _ancho(ws, [16, 34, 15, 15, 15, 15, 15, 15, 15, 15, 40])


def generar(res: Resultado, casillas: dict[int, float], ruta: str, cfg: dict | None = None,
            presentado: dict | None = None, conciliacion: dict | None = None) -> None:
    wb = Workbook()
    _hoja_formulario(wb, res, casillas, cfg or {}, presentado)
    ws = wb["Formulario 350"]
    if conciliacion is None:
        estado = "Sin cruzar con el balance (use --balance)"
    elif conciliacion.get("sin_saldos"):
        estado = "CRUCE INCOMPLETO: la fuente no trae saldos por cuenta; revise la hoja Cruce con balance"
    elif conciliacion["ok"]:
        estado = "Cruzado con el balance: auxiliar y balance cuadran"
    else:
        estado = "NO CONCILIADO: revise la hoja Cruce con balance antes de presentar"
    ws.insert_rows(2)
    ws["A2"] = estado
    ws["A2"].font = Font(bold=True, color="006100" if conciliacion and conciliacion["ok"] else "9C0006")
    if conciliacion:
        _hoja_conciliacion(wb, conciliacion)
    if presentado:
        _hoja_comparacion(wb, casillas, presentado)

    ws = wb.create_sheet("Hallazgos")
    cab = ["Comprobante", "Tercero", "Persona", "Impuesto", "Concepto", "Cuenta", "Tarifa", "Base",
           "Contabilizada", "Esperada", "Diferencia", "A declarar", "Estado", "Observación", "Norma"]
    ws.append(cab)
    for c in ws[1]:
        c.font = NEGRITA
    orden = {"OMISION": 0, "DIFERENCIA": 1, "REVISAR": 2, "OK": 3}
    for h in sorted(res.hallazgos, key=lambda h: (orden[h.estado], h.impuesto, h.comprobante)):
        ws.append([h.comprobante, h.tercero, h.persona, h.impuesto, h.concepto, h.cuenta, h.tarifa, h.base,
                   h.contabilizada, h.esperada, h.diferencia, h.a_declarar, h.estado, h.observacion, h.norma])
        r = ws.max_row
        ws.cell(r, 7).number_format = "0.0%"
        for col in range(8, 13):
            ws.cell(r, col).number_format = PESOS
        ws.cell(r, 13).fill = PatternFill("solid", fgColor=COLOR[h.estado])
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    _ancho(ws, [13, 38, 10, 9, 18, 14, 8, 14, 14, 14, 12, 14, 12, 50, 40])

    ws = wb.create_sheet("ReteICA")
    ica = [h for h in res.hallazgos if h.impuesto == "ica" and h.contabilizada]
    ws.append(["Tercero", "Base", "Retenido"])
    for c in ws[1]:
        c.font = NEGRITA
    por_tercero = defaultdict(lambda: [0.0, 0.0])
    for h in ica:
        por_tercero[h.tercero][0] += h.base or 0
        por_tercero[h.tercero][1] += h.contabilizada
    for t, (b, r) in sorted(por_tercero.items()):
        ws.append([t, b, r])
    ws.append(["TOTAL", sum(v[0] for v in por_tercero.values()), sum(v[1] for v in por_tercero.values())])
    for c in ws[ws.max_row]:
        c.font = NEGRITA
    for row in ws.iter_rows(min_row=2, min_col=2, max_col=3):
        for c in row:
            c.number_format = PESOS
    _ancho(ws, [45, 16, 14])

    ws = wb.create_sheet("Resumen y avisos")
    conteo = defaultdict(int)
    for h in res.hallazgos:
        conteo[h.estado] += 1
    ws.append(["Estado", "Cantidad"])
    for c in ws[1]:
        c.font = NEGRITA
    for e in ("OK", "DIFERENCIA", "OMISION", "REVISAR"):
        ws.append([e, conteo[e]])
        ws.cell(ws.max_row, 1).fill = PatternFill("solid", fgColor=COLOR[e])
    ws.append([])
    if res.autorretenciones:
        ws.append(["Autorretenciones", "Base", "Tarifa", "Valor"])
        for c in ws[ws.max_row]:
            c.font = NEGRITA
        for a in res.autorretenciones:
            ws.append([a["nombre"], a["base"], a["tarifa"], a["valor"]])
            ws.cell(ws.max_row, 2).number_format = PESOS
            ws.cell(ws.max_row, 3).number_format = "0.00%"
            ws.cell(ws.max_row, 4).number_format = PESOS
        ws.append([])
    ws.append(["Avisos"])
    ws.cell(ws.max_row, 1).font = NEGRITA
    for a in res.avisos:
        ws.append([a])
        ws.cell(ws.max_row, 1).alignment = Alignment(wrap_text=True)
    _ancho(ws, [110, 10])

    wb.save(ruta)

"""Informe al cliente en Excel: formulario 350, reteICA, hallazgos y avisos."""

from __future__ import annotations

from collections import defaultdict

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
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


def generar(res: Resultado, casillas: dict[int, float], ruta: str) -> None:
    wb = Workbook()

    ws = wb.active
    ws.title = "Formulario 350"
    ws.append([f"{res.cliente} – Formulario 350 borrador – periodo {res.periodo}"])
    ws["A1"].font = Font(bold=True, size=13)
    ws.append(["Casilla", "Concepto", "Valor"])
    for c in ws[2]:
        c.font = NEGRITA
    for k, v in casillas.items():
        ws.append([k, NOMBRES_350.get(k, ""), v])
        ws.cell(ws.max_row, 3).number_format = PESOS
        if k in (130, 134, 136, 138):
            for c in ws[ws.max_row]:
                c.font = NEGRITA
    if 77 not in casillas:
        ws.append([77, "Rentas de trabajo – base: tomar de la nómina", None])
        ws.cell(ws.max_row, 3).fill = PatternFill("solid", fgColor="FFFF00")
    _ancho(ws, [9, 38, 16])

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
    ws.append(["Avisos"])
    ws.cell(ws.max_row, 1).font = NEGRITA
    for a in res.avisos:
        ws.append([a])
        ws.cell(ws.max_row, 1).alignment = Alignment(wrap_text=True)
    _ancho(ws, [110, 10])

    wb.save(ruta)

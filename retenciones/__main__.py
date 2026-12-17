"""Uso:
python -m retenciones --auxiliar aux.xls --puc puc.xls --balance balance.xls \
    --cliente config/cliente.json --periodo 2026-11 --salida out/
python -m retenciones --fuente netsuite --cliente config/cliente.json --periodo 2026-11
python -m retenciones.servicio   (servicio web para el agente; ver README)
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .ejecutar import a_json, enviar_n8n, ejecutar  # noqa: F401  (re-exportados para compatibilidad)


def main() -> None:
    p = argparse.ArgumentParser(description="Liquida y valida retenciones desde la contabilidad.")
    p.add_argument("--fuente", choices=["archivo", "netsuite"])
    p.add_argument("--auxiliar", help="Libro auxiliar .xls (fuente archivo)")
    p.add_argument("--puc")
    p.add_argument("--cliente", required=True)
    p.add_argument("--reglas")
    p.add_argument("--periodo", required=True, help="AAAA-MM")
    p.add_argument("--base-nomina", type=float, help="Base de rentas de trabajo (casilla 77)")
    p.add_argument("--salida", default="out")
    p.add_argument("--balance", help="Balance de comprobación .xls para cruzar el auxiliar antes de generar el 350")
    p.add_argument("--presentado", help="JSON con las casillas del 350 ya presentado, para compararlas")
    p.add_argument("--enviar-n8n", metavar="URL", help="Webhook de n8n que recibe el resultado (token en N8N_TOKEN)")
    a = p.parse_args()
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass
    cfg = json.loads(Path(a.cliente).read_text(encoding="utf-8"))
    try:
        r = ejecutar(cfg, a.periodo, fuente_tipo=a.fuente, auxiliar=a.auxiliar, puc=a.puc, balance=a.balance,
                     presentado=a.presentado, base_nomina=a.base_nomina, salida=a.salida,
                     enviar_url=a.enviar_n8n, reglas_ruta=a.reglas)
    except (FileNotFoundError, ValueError) as e:
        raise SystemExit(str(e))
    if r["conciliado"] is not None:
        print(f"Cruce auxiliar vs balance: {r['cuentas_cruzadas'] - r['cuentas_con_diferencia']} de "
              f"{r['cuentas_cruzadas']} cuentas OK")
        for c in r["cifras_balance"]:
            print(f"  {c['estado']:8} {c['concepto']}")
        if not r["conciliado"]:
            print("ATENCIÓN: el auxiliar no cuadra con el balance; el formulario queda marcado como NO CONCILIADO.")
    if r["vencimiento"]:
        print(f"Vencimiento ({r['vencimiento']['tipo']}): {r['vencimiento']['fecha']} – {r['vencimiento']['estado']}")
    if r["envio_n8n"]:
        print("n8n:", r["envio_n8n"])
    print(f"Casilla 130 renta: {r['casilla_130']:,.0f}")
    print(f"Casilla 134 IVA:   {r['casilla_134']:,.0f}")
    print(f"Casilla 138 total: {r['casilla_138']:,.0f}")
    print(f"OMISION: {r['omisiones']}\nDIFERENCIA: {r['diferencias']}\nREVISAR: {r['por_revisar']}")
    for aviso in r["avisos"]:
        print("AVISO:", aviso)
    print("Informe:", r["informe"])


if __name__ == "__main__":
    main()

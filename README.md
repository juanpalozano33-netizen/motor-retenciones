# Motor de retenciones

Liquida y valida la retención en la fuente (renta, IVA), la reteICA y las autorretenciones a partir de la
contabilidad del cliente, cruza el libro auxiliar contra el balance y genera el Formulario 350 en el formato
de la DIAN, con su fecha límite. Un agente en n8n pregunta al equipo contable si la información del mes está
lista y, cuando lo confirman, ejecuta el motor.

> Es una herramienta de revisión: cada informe lo valida y firma un contador antes de presentar.

## Estado

| Componente | Estado |
|---|---|
| Motor (reglas 2026, omisiones, reteIVA, reteICA, autorretención, 350) | Listo; probado con noviembre de 2026 de un cliente real: coincide casilla por casilla con el 350 presentado, salvo 4 omisiones detectadas |
| Cruce auxiliar contra balance | Listo con archivos .xls (255 de 255 cuentas cuadran en la prueba) |
| Calendario | 2026 oficial; 2027 provisional por días hábiles |
| Adaptador NetSuite | Escrito y probado con respuestas simuladas; falta prueba real |
| Servicio web | Listo y probado localmente; falta desplegar en el servidor |
| Flujos de n8n | Creados, sin publicar |
| Agente de n8n | Borrador validado; falta el servidor para activarlo |

Pendientes y mejoras: [`docs/MEJORAS.md`](docs/MEJORAS.md).

## Arquitectura

```mermaid
flowchart LR
    Equipo["Equipo contable"] <-- "correo" --> Agente["Agente (n8n)"]
    Agente -- "confirmado" --> Servicio["Servicio del motor<br/>(servidor propio)"]
    Servicio --> Motor["Motor"]
    Motor -- "lee" --> ERP["NetSuite o archivos .xls"]
    Motor -- "resultado" --> Flujo["Flujo recibir resultados (n8n)"]
    Flujo --> Tablas[("Tablas n8n")]
    Flujo -- "omisiones" --> Contador["Contador"]
    Agente -- "resumen" --> Contador
```

Detalle, ciclo mensual y estados del agente: [`docs/ARQUITECTURA.md`](docs/ARQUITECTURA.md).

## Inicio rápido

Requiere Python 3.12 o superior.

```bash
pip install -r requirements.txt
cp .env.example .env            # solo si se usa NetSuite o el envío a n8n
python -m retenciones \
  --cliente /ruta/clientes/empocabal.json --periodo 2026-11 \
  --auxiliar auxiliar.xls --puc puc.xls --balance balance.xls \
  --presentado presentado.json --salida out/
```

Resultado en `out/`: `retenciones_2026-11.xlsx` y `retenciones_2026-11.json`.

### Opciones de la línea de comandos

| Opción | Uso |
|---|---|
| `--cliente` | Configuración del cliente (obligatoria). Ver [`docs/CONFIGURACION_CLIENTE.md`](docs/CONFIGURACION_CLIENTE.md) |
| `--periodo` | `AAAA-MM` (obligatoria) |
| `--fuente` | `archivo` o `netsuite`; por defecto, la de la configuración |
| `--auxiliar`, `--puc` | Libro auxiliar y plan de cuentas en .xls |
| `--balance` | Balance de comprobación .xls: activa el cruce antes de generar el 350 |
| `--base-nomina` | Base de la casilla 77; por defecto, la de la configuración |
| `--presentado` | JSON del 350 ya presentado: compara casilla por casilla y verifica la oportunidad |
| `--enviar-n8n URL` | Envía el resultado al flujo de n8n (token en `N8N_TOKEN`) |
| `--reglas` | Archivo de reglas; por defecto `config/reglas_<año del periodo>.json` |

## El informe

| Hoja | Contenido |
|---|---|
| Formulario 350 | Formato DIAN: renta PJ/PN, autorretenciones, totales 129–138, fecha límite, estado del cruce |
| Cruce con balance | Cifras del 350 contra el balance y saldo final de cada cuenta de retención |
| Auxiliar vs balance | Cuenta por cuenta: saldo inicial, débitos, créditos y saldo final |
| Comparación con presentado | Casilla por casilla (con `--presentado`) |
| Hallazgos | Cada retención: OK, DIFERENCIA, OMISION o REVISAR, con base, tarifa y norma |
| ReteICA | Base y retención por tercero |
| Resumen y avisos | Conteos, autorretenciones y advertencias |

Todas las casillas se aproximan al múltiplo de mil (art. 577 E.T.).

## Qué revisa el motor

- **Retenciones practicadas:** base × tarifa contra lo contabilizado. En aseo y vigilancia, sobre el AIU (mínimo 10 %).
- **Omisiones:** comprobantes con cuenta por pagar, sin retención y por encima de la base mínima vigente.
  Las bases cambian por fecha (Decreto 572 de 2025 y su suspensión del 8 de mayo al 30 de junio de 2026).
- **Casos por revisar:** personas naturales (art. 383), autorretenedores y empresas de servicios públicos,
  posibles no contribuyentes, combustibles, IVA sin reteIVA.
- **ReteIVA** (15 % del IVA) y **reteICA** (tarifa municipal del cliente).
- **Autorretenciones**, si el RUT del cliente lo indica: base = ingresos netos del periodo.
- **Cruce con el balance:** auxiliar cuenta por cuenta, cuadre interno, cifras del 350 y saldos finales.
- **Fecha límite** por último dígito del NIT y oportunidad de la presentación.

## Servicio web

```bash
MOTOR_TOKEN=... CLIENTES_DIR=/datos/clientes SALIDA_DIR=/datos/salida python -m retenciones.servicio
```

- `GET /salud`
- `POST /ejecutar` con `{"cliente": "empocabal", "periodo": "2026-12"}` y `Authorization: Bearer <MOTOR_TOKEN>`

Respuestas: 200 (resumen), 400 (datos inválidos), 401 (token), 404 (cliente no configurado), 409 (ejecución en
curso), 422 (faltan archivos del periodo), 500 (error). Despliegue: [`docs/DESPLIEGUE.md`](docs/DESPLIEGUE.md).

## n8n

| Elemento | Tipo | Función |
|---|---|---|
| Agente de retenciones | Agente | Pregunta al equipo, interpreta la respuesta, ejecuta el motor, avisa al contador |
| Retenciones: ejecutar motor | Flujo (herramienta del agente) | Llama a `POST /ejecutar` con el token |
| Retenciones: recibir resultados del motor | Flujo (webhook) | Guarda periodo, hallazgos y casillas; avisa si hay omisiones |
| `retenciones_consultas` | Tabla | Estado del seguimiento por cliente y periodo |
| `retenciones_periodos`, `retenciones_hallazgos`, `retenciones_casillas_350` | Tablas | Resultados del motor |

## Configuración

| Archivo | Contenido |
|---|---|
| `config/reglas_AAAA.json` | UVT, bases por vigencia, tarifas, casillas del 350, redondeo |
| `config/calendario_retencion_AAAA.json` | Fechas límite por periodo y último dígito del NIT (`tipo`: oficial o provisional) |
| `<cliente>.json` (fuera del repositorio) | Plan de cuentas, RUT, fuente de datos, autorretenciones, nómina |
| `.env` (fuera del repositorio) | `MOTOR_TOKEN`, `N8N_WEBHOOK_URL`, `N8N_TOKEN`, credenciales `NS_*` |

El calendario provisional se calcula con `python herramientas/calendario.py 2027`: los dígitos 1 a 0 vencen
entre el 7.º y el 16.º día hábil del mes siguiente, regla que reproduce exactamente el calendario 2026.

## Seguridad y datos

- Los datos de clientes (configuraciones, auxiliares, balances, informes, RUT) **nunca** van al repositorio;
  `.gitignore` excluye `out/`, `.xls`, `.xlsx`, `.csv` y `.env`.
- Tokens distintos para cada conexión, rotación anual: ver [`docs/RUNBOOK.md`](docs/RUNBOOK.md) §6.
- Acceso de solo lectura al software contable.
- El agente solo escribe a direcciones fijas y trata los correos recibidos como datos, no como instrucciones.

## Pruebas

```bash
for t in tests/test_*.py; do python "$t"; done
```

Cubren reglas y formulario, cruce con balance, calendario (contra el oficial 2026), NetSuite (respuestas
simuladas), envío a n8n y servicio web. Usan solo datos inventados.

## Estructura

```
retenciones/
  motor.py            reglas de retención por comprobante
  formulario350.py    casillas y redondeo
  conciliacion.py     cruce auxiliar / balance / 350
  vencimientos.py     fecha límite y oportunidad
  informe.py          Excel en formato DIAN
  ejecutar.py         orquestación (CLI y servicio)
  servicio.py         servicio web
  adaptadores/        archivo .xls, balance .xls, NetSuite
config/               reglas y calendarios
herramientas/         cálculo de festivos y calendario
docs/                 arquitectura, runbook, despliegue, configuración, mejoras
tests/                pruebas con datos inventados
```

## Documentación

- [Arquitectura y diagramas](docs/ARQUITECTURA.md)
- [Runbook de operación](docs/RUNBOOK.md)
- [Configuración de un cliente](docs/CONFIGURACION_CLIENTE.md)
- [Despliegue en servidor propio](docs/DESPLIEGUE.md)
- [Mejoras pendientes](docs/MEJORAS.md)

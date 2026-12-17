# Motor de retenciones multi-software

Liquida y valida la retención en la fuente (renta, IVA) y la reteICA a partir de la
contabilidad del cliente, sin depender de un software contable concreto.

```
Software contable ──► Adaptador ──► Motor de reglas ──► Formulario 350 + reteICA + informe
 (archivo / API / SQL)   (Movimientos)   (reglas_2026.json      (Excel para el cliente)
                                          + config del cliente)
```

## Piezas

| Pieza | Archivo | Qué hace |
|---|---|---|
| Modelo común | `retenciones/modelos.py` | `Movimiento`, `Hallazgo`, `Resultado` |
| Adaptadores | `retenciones/adaptadores/` | Traducen cada software a `Movimiento`. Hoy: libro auxiliar en `.xls` y **NetSuite** (SuiteQL por REST con Token-Based Authentication). Previstos: otras API y SQL de solo lectura |
| Reglas del año | `config/reglas_2026.json` | UVT, bases mínimas por vigencia (Decreto 572 de 2025 y su suspensión), tarifas, casillas del 350 |
| Configuración del cliente | `config/cliente_*.json` | Plan de cuentas: cuentas de retención y su tarifa, IVA mayor valor, cuentas por pagar, tarifa de reteICA |
| Motor | `retenciones/motor.py` | Por cada causación: base, retención esperada, estado OK / DIFERENCIA / OMISION / REVISAR |
| Formulario | `retenciones/formulario350.py` | Casillas 29–138 |
| Informe | `retenciones/informe.py` | Excel con formulario, hallazgos, reteICA y avisos |

Estados:

- **OK**: coincide con base × tarifa (±1 peso).
- **DIFERENCIA**: practicada con otro valor.
- **OMISION**: debió retenerse y no se hizo (art. 370 E.T.); se suma al formulario.
- **REVISAR**: depende de datos que la contabilidad no trae: RUT (autorretenedor, gran contribuyente, régimen simple), art. 383, combustibles.

## Uso

```bash
python -m retenciones --auxiliar auxiliar.xls --puc puc.xls \
  --cliente config/cliente_ejemplo_empocabal.json --periodo 2026-11 \
  --base-nomina 0 --salida out/
python tests/test_motor.py && python tests/test_netsuite.py && python tests/test_envio_n8n.py && python tests/test_conciliacion.py && python tests/test_calendario.py && python tests/test_servicio.py
```

### Autorretención y comparación con lo presentado

Si el RUT del cliente lo marca como autorretenedor (`"rut": {"autorretenedor": true}` en su configuración), el motor
calcula cada autorretención de la lista `autorretenciones`: base = créditos menos débitos de las cuentas de ingreso
indicadas en el periodo, por la tarifa configurada. Va a las casillas 59/68 (art. 114-1) y 60–67/69–76.

Todas las casillas se aproximan al múltiplo de mil (art. 577 E.T.). Con `--presentado archivo.json`
(`{"casillas": {"130": 174130000, ...}}`) el informe agrega una hoja que compara casilla por casilla.

### Cruce con el balance antes del 350

Con `--balance balance.xls` el motor cruza, antes de armar el formulario:

1. Cada cuenta del auxiliar contra el balance: saldo inicial, débitos, créditos y saldo final.
2. Cuentas del balance con movimiento que no tienen auxiliar, y el cuadre interno del balance.
3. Las cifras del 350 contra el balance: retenciones practicadas, reteIVA, reteICA y base de autorretención.
4. El saldo final de cada cuenta de retención contra lo declarado (más omisiones), con la explicación de cada diferencia.

Si algo no cuadra, el formulario sale marcado como NO CONCILIADO.

### Calendario tributario

`config/calendario_retencion_2026.json` trae los plazos oficiales del 350 por periodo y último dígito del NIT
(sin dígito de verificación). `config/calendario_retencion_2027.json` es **provisional**: lo calcula
`herramientas/calendario.py` con la regla de días hábiles (dígitos 1 a 0 = días hábiles 7 a 16 del mes siguiente),
que reproduce exactamente el calendario 2026. Cuando salga el decreto 2027, reemplazar ese archivo con las fechas
oficiales y cambiar `"tipo"` a `"oficial"`.

El informe muestra la fecha límite y si la declaración se presentó a tiempo (con la fecha de `--presentado`).

### Servicio web y agente

`python -m retenciones.servicio` expone `POST /ejecutar` para que el agente de n8n corra el motor cuando el
equipo contable confirma que la información está lista. Instalación en `DESPLIEGUE.md`.

### NetSuite

1. En NetSuite: activar *REST Web Services* y *Token-Based Authentication*, crear un rol de **solo lectura**
   (transacciones, plan de cuentas, REST Web Services, inicio de sesión con tokens), la integración y el token.
2. Copiar `.env.example` a `.env` y llenar las cinco credenciales. El `.env` nunca se sube.
3. Revisar en el *Records Catalog* que los campos de `CONSULTA_MOVIMIENTOS` existan en la cuenta.
4. Probar primero con un mes ya declarado:

```bash
python -m retenciones --fuente netsuite --cliente config/cliente_ejemplo_empocabal.json --periodo 2026-11
```

Las cuentas que NetSuite entregue sin puntos (`24360301`) se convierten al formato CGN (`2.4.36.03.01`).

Requisitos: `pip install -r requirements.txt`.

## Agregar otro software

1. Crear `retenciones/adaptadores/<software>.py` con una clase que herede de `AdaptadorContable`
   e implemente `movimientos()` y `nombres_cuentas()`.
2. Copiar `config/cliente_ejemplo_empocabal.json` y ajustar las cuentas al plan del cliente.
3. Correr con datos de un mes ya declarado y comparar contra el 350 presentado.

## Flujo con n8n

```
n8n (cron mensual o webhook)
  ├─ Lee: NetSuite (SuiteQL) / archivo en Drive / consulta SQL
  ├─ Llama a este motor (empacado como API) y recibe retenciones_AAAA-MM.json
  ├─ Guarda en tablas de datos de n8n:
  │    retenciones_periodos     un registro por cliente y mes, con totales
  │    retenciones_hallazgos    omisiones, diferencias y casos por revisar
  │    retenciones_casillas_350 casillas del formulario
  ├─ Si hay OMISION o DIFERENCIA → aviso al contador
  └─ Adjunta el Excel al cliente
```

Para enviar el resultado al flujo de n8n, poner `N8N_TOKEN` en el `.env` (el mismo valor de la credencial
Header Auth del webhook) y agregar `--enviar-n8n https://<tu-instancia>/webhook/retenciones`. Solo acepta `https://`.

El motor genera, junto al Excel, `retenciones_AAAA-MM.json` con las filas listas para esas tres tablas.
`n8n/supabase_schema.sql` queda como alternativa si más adelante se pasa a Supabase.

## Datos

Las pruebas usan datos inventados. **No subir al repositorio** auxiliares, balances ni informes
de clientes reales: `out/` y los `.xls` están en `.gitignore`.

Este motor es una ayuda de revisión: el contador valida cada hallazgo antes de declarar.

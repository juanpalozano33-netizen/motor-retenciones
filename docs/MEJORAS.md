# Mejoras pendientes

Resultado de la revisión del código y de la operación (diciembre de 2026). La prioridad **alta** son los
puntos que pueden cambiar cifras del 350 o detener el motor; **media**, los de robustez y operación;
**baja**, los de producto.

## Alta: afectan cifras o bloquean la operación

| # | Mejora | Situación actual | Riesgo si no se hace |
|---|---|---|---|
| A1 | `config/reglas_2027.json` con la UVT 2027 | Solo existe 2026 | El motor no corre periodos de 2027 (enero vence en febrero) |
| A2 | Clasificar persona natural o jurídica por NIT o por un maestro de terceros | Se deduce del nombre (S.A.S, LTDA…) | Tarifas y casillas PJ/PN equivocadas cuando el nombre no lo dice |
| A3 | Concepto de los comprobantes sin retención por mapa cuenta → concepto en la configuración | Se deduce de palabras del nombre de la cuenta | Omisiones con tarifa o base mínima equivocada |
| A4 | Base mínima acumulada por tercero en el mes y por operación | Se evalúa por comprobante | Omisiones no detectadas cuando un pago se parte en varias facturas pequeñas |
| A5 | Retención del art. 383 con la tabla y la depuración | Solo avisa que hay que revisarla | Los contratistas personas naturales quedan sin cálculo |
| A6 | Base de nómina (casilla 77) desde un archivo o sistema de nómina | Se digita por periodo en la configuración | Casilla vacía o desactualizada |
| A7 | Pasar a las reglas los valores fijos del código | IVA 19 % (AIU) y 0,1 % de combustibles están en `motor.py` | Un cambio de tarifa exige tocar código |
| A8 | Retenciones en exceso (casillas 129 y 133) y pagos al exterior (55–58, 109–112) | No se calculan | 350 incompleto en esos casos |

## Media: robustez y operación

| # | Mejora | Situación actual |
|---|---|---|
| M1 | NetSuite: traer saldos por cuenta para el cruce y probar con una cuenta sandbox real | El adaptador está probado solo con respuestas simuladas; el cruce queda "incompleto" |
| M2 | Agente: clientes en una tabla de n8n en lugar de las instrucciones | EMPOCABAL está escrito en las instrucciones |
| M3 | Agente: leer la respuesta por hilo del correo y aceptar varias direcciones del equipo | Filtra por un solo remitente y fecha |
| M4 | Servicio: ejecución en segundo plano con cola y registro de auditoría (quién, cuándo, versión de reglas, resultado) | La llamada espera a que termine; solo hay registro de acceso |
| M5 | Integración continua: correr las pruebas en cada cambio (GitHub Actions) | Las pruebas se corren a mano |
| M6 | Flujo "recibir resultados": credencial propia y publicación | Tiene asignada la credencial de otro proyecto |
| M7 | Vigilancia automática del calendario 2027 | Tarea programada pendiente de autorización |
| M8 | ReteICA: tarifa por actividad y municipio, y borrador de la declaración municipal | Una sola tarifa por cliente |
| M9 | Guardar en n8n las autorretenciones que el motor ya envía | El JSON las trae, pero el flujo no las guarda |

## Baja: producto

| # | Mejora | Nota |
|---|---|---|
| B1 | Informe en PDF con el formato del 350 y espacio de firma | Hoy es Excel |
| B2 | Repositorio privado para la versión comercial y licencia | Ver el plan de producto |
| B3 | Panel para el contador: marcar hallazgos resueltos y aprobar el 350 | Hoy se hace en la tabla de n8n |
| B4 | Decidir si se conserva el esquema de Supabase (`n8n/supabase_schema.sql`) | Se eligieron tablas de n8n |
| B5 | Notificación al equipo cuando el 350 queda presentado | Cierra el ciclo con el cliente |

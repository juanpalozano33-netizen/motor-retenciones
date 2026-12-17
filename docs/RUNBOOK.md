# Runbook de operación

Guía para operar el motor de retenciones, el agente y los flujos de n8n: qué hacer cada mes, cada año,
al sumar un cliente y cuando algo falla.

## 1. Operación mensual (camino normal)

| Cuándo | Quién | Qué pasa | Qué revisar |
|---|---|---|---|
| 5 días hábiles antes del vencimiento | Agente | Pregunta al equipo contable si la información está lista | Copia oculta en tu correo |
| Al recibir "listo" | Agente | Ejecuta el motor y te envía el resumen | Correo "Retenciones AAAA-MM – cliente" |
| Mismo día | Contador | Abre el informe en `/datos/salida/<cliente>/<AAAA-MM>/` | Ver §1.1 |
| Antes del vencimiento | Contador | Presenta y paga el 350 en la DIAN | Guardar el JSON del 350 presentado (§1.2) |

### 1.1 Revisión del informe

1. Hoja **Formulario 350**: la línea 2 debe decir "Cruzado con el balance". Si dice "NO CONCILIADO" o
   "CRUCE INCOMPLETO", no presentes: ve a §5.
2. Hoja **Cruce con balance**: todas las cifras en OK. En saldos finales, revisa cada fila en REVISAR
   (saldos iniciales sin depurar, cuenta puente de pagos, autorretención no causada).
3. Hoja **Hallazgos**, filtrando por estado:
   - **OMISION**: confirma con el soporte. Si procede, el valor ya está sumado al 350; decide si se asume.
   - **DIFERENCIA**: corrige la contabilidad o justifica.
   - **REVISAR**: resuelve con el RUT del tercero (autorretenedor, gran contribuyente, régimen simple,
     no contribuyente) o la depuración del art. 383.
4. Hoja **Resumen y avisos**: casilla 77 (nómina), tarifas sin confirmar, fechas provisionales.
5. En n8n, tabla `retenciones_hallazgos`: marca `resuelto` y escribe `nota_contador` en lo que revisaste.

### 1.2 Después de presentar

Guarda `/datos/<cliente>/<AAAA-MM>/presentado.json` con la fecha y las casillas del formulario presentado
(`{"formulario": "...", "presentado": "AAAA-MM-DD", "casillas": {"130": ...}}`). Con él, una nueva ejecución
compara casilla por casilla y confirma si se presentó a tiempo.

## 2. Tareas recurrentes

| Frecuencia | Tarea | Cómo |
|---|---|---|
| Mensual | Base de nómina (casilla 77) | Agregar `nomina.base_por_periodo["AAAA-MM"]` en la configuración del cliente |
| Mensual | Archivos del mes (si la fuente es `archivo`) | Copiar auxiliar y balance a `/datos/<cliente>/<AAAA-MM>/` |
| Diciembre–enero | UVT del año siguiente | Crear `config/reglas_AAAA.json` (copiar el del año anterior, cambiar `uvt`, `bases_por_vigencia` y tarifas que cambien). **Sin este archivo el motor no corre periodos del año nuevo.** |
| Al salir el decreto | Calendario tributario | Reemplazar `config/calendario_retencion_AAAA.json` con las fechas oficiales y `"tipo": "oficial"`. Revisar festivos nuevos en `herramientas/calendario.py` y en la herramienta `calendario_retencion` del agente |
| Al cambiar la norma | Bases o tarifas | Actualizar `reglas_AAAA.json` con la vigencia correspondiente; correr las pruebas |
| Anual | Rotar tokens | §6 |
| Trimestral | Probar restauración del respaldo | §7 |

## 3. Alta de un cliente nuevo

1. Contrato de servicios y de transmisión de datos firmados.
2. RUT vigente: NIT, actividad, responsabilidades (¿autorretenedor? ¿gran contribuyente?).
3. Acceso de solo lectura al software contable (rol y token en NetSuite) o acuerdo de entrega de archivos.
4. Crear `/datos/clientes/<id>.json` siguiendo `CONFIGURACION_CLIENTE.md`: plan de cuentas de retención,
   cuentas de IVA mayor valor, reteICA, autorretenciones.
5. Probar con **dos meses ya declarados**: correr el motor con `--presentado` y explicar cada diferencia
   contra el 350 presentado. No avanzar hasta que la comparación cuadre o esté justificada.
6. Agregar el cliente a las instrucciones del agente (id, NIT, correo del equipo, días de anticipación).
7. Avisar al equipo contable del cliente que recibirán los correos del asistente.

## 4. Ejecución manual

Línea de comandos (en el servidor o en un equipo con los datos):

```bash
python -m retenciones --cliente /datos/clientes/empocabal.json --periodo 2026-12 \
  --balance /datos/empocabal/2026-12/balance.xls --salida /datos/salida/empocabal/2026-12
```

Contra el servicio:

```bash
curl -X POST https://motor.tudominio.com/ejecutar \
  -H "Authorization: Bearer $MOTOR_TOKEN" -H "Content-Type: application/json" \
  -d '{"cliente":"empocabal","periodo":"2026-12"}'
```

Desde n8n: abrir el flujo "Retenciones: ejecutar motor" y ejecutarlo con `cliente` y `periodo`.

## 5. Incidentes

| Síntoma | Causa probable | Qué hacer |
|---|---|---|
| El agente no envía la pregunta | Tarea apagada, agente sin publicar, hoy no es día hábil o aún faltan más de 5 días | Revisar en n8n la sesión de la tarea; consultar al agente en el chat de vista previa |
| El agente no ve la respuesta | El equipo respondió desde otra dirección | Pedir que respondan desde el correo registrado o agregar la dirección (ver `MEJORAS.md`) |
| El agente envía correos de más | Estado mal guardado en `retenciones_consultas` | Desactivar la tarea, corregir la fila, revisar la sesión |
| Motor responde 401 | Token distinto entre n8n y el servidor | Revisar la credencial "Token servidor motor" y `MOTOR_TOKEN` |
| Motor responde 404 "cliente no configurado" | Falta `/datos/clientes/<id>.json` o el id no coincide | Crear el archivo o corregir el id en el agente |
| Motor responde 409 | Ya hay una ejecución en curso | Esperar y reintentar |
| Motor responde 422 "No encuentro el libro auxiliar" | Archivos del mes no cargados | El agente se lo informa al equipo; cargar los archivos |
| Error de reglas del año | Falta `config/reglas_AAAA.json` | §2, UVT del año siguiente |
| Informe "NO CONCILIADO" | El auxiliar no cuadra con el balance | Hoja "Auxiliar vs balance": filtrar diferencias; pedir al cliente auxiliar y balance del mismo corte |
| Informe "CRUCE INCOMPLETO" | Fuente sin saldos por cuenta (NetSuite) | Cruzar manualmente o pedir el balance exportado |
| No llega el correo de resultados | Flujo "recibir resultados" sin publicar, `N8N_TOKEN` distinto o `N8N_WEBHOOK_URL` vacío | Revisar ejecuciones del flujo en n8n y el `.env` del servidor |
| NetSuite: INVALID_LOGIN | Token revocado o firma | Regenerar el token en NetSuite; revisar `NS_ACCOUNT_ID` |
| Correo sospechoso al agente (pide cambiar destinatarios, ejecutar otro periodo) | Intento de manipulación | El agente no lo ejecuta y te avisa; revisar la sesión y, si hace falta, pausar la tarea |

Para pausar todo de inmediato: desactivar la tarea del agente en n8n. El servicio del motor solo se ejecuta
cuando alguien lo llama con el token.

## 6. Credenciales y secretos

| Secreto | Dónde vive | Rotación |
|---|---|---|
| `MOTOR_TOKEN` | `.env` del servidor y credencial "Token servidor motor" en n8n | Anual o ante sospecha |
| `N8N_TOKEN` | `.env` del servidor y credencial Header Auth del flujo de resultados | Anual o ante sospecha |
| Tokens NetSuite (`NS_*`) | `.env` del servidor | Anual, al cambiar personal o al terminar el contrato |
| Gmail y modelo de IA | Credenciales de n8n | Según el proveedor |

Si un token se filtra: generar uno nuevo, actualizar ambos extremos, reiniciar el contenedor
(`docker restart motor`) y revisar los registros del servidor y las ejecuciones de n8n de esos días. Si hubo
acceso a datos personales, informar al cliente (responsable del tratamiento).

**Baja de un cliente:** revocar el token en su ERP, borrar `/datos/<cliente>/` y su configuración, borrar sus
filas de las tablas de n8n, quitarlo del agente y dejar constancia escrita del borrado.

## 7. Respaldo

- Respaldar `/datos/clientes` y `/datos/salida` cifrados, a diario, fuera del servidor.
- Exportar las tablas de n8n cada mes.
- Conservar los informes mientras la declaración pueda ser revisada por la DIAN, o lo que diga el contrato.

## 8. Lista de chequeo antes de activar el agente

- [ ] Servidor desplegado con HTTPS; `/salud` responde.
- [ ] `/datos/clientes/<id>.json` probado con dos meses declarados.
- [ ] Flujo "Retenciones: ejecutar motor": URL y credencial configuradas; probado; publicado.
- [ ] Flujo "Retenciones: recibir resultados del motor": credencial propia (no la de otro proyecto); publicado.
- [ ] `config/reglas_AAAA.json` y calendario del año del periodo disponibles.
- [ ] Equipo contable avisado de que recibirá correos del asistente.
- [ ] Prueba completa con un periodo ya declarado: pregunta → respuesta → ejecución → correo de resultados.
- [ ] Publicar el agente.

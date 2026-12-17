# Arquitectura

El sistema tiene tres partes: el **motor** (Python), que liquida y valida; el **servicio web**, que expone el
motor en un servidor propio; y **n8n**, donde viven el agente que conversa con el equipo contable y los
flujos que guardan resultados y avisan al contador.

## 1. Componentes

```mermaid
flowchart LR
    subgraph Cliente["Cliente (p. ej. EMPOCABAL)"]
        ERP["Software contable<br/>NetSuite o exportación .xls"]
        Equipo["Equipo contable<br/>(correo)"]
    end

    subgraph Servidor["Servidor propio (Docker + HTTPS)"]
        Servicio["Servicio web<br/>POST /ejecutar"]
        Motor["Motor de retenciones<br/>reglas + cruce + 350"]
        Datos[("/datos<br/>config de clientes,<br/>archivos del mes, informes")]
    end

    subgraph N8N["n8n"]
        Agente["Agente de retenciones<br/>(tarea cada 2 h)"]
        FlujoMotor["Flujo: ejecutar motor"]
        FlujoRes["Flujo: recibir resultados"]
        Tablas[("Tablas de datos<br/>consultas, periodos,<br/>hallazgos, casillas 350")]
    end

    Contador["Juan Pablo<br/>(contador)"]

    Agente -- "pregunta / recordatorio" --> Equipo
    Equipo -- "respuesta" --> Agente
    Agente -- "estado" --> Tablas
    Agente -- "confirmado" --> FlujoMotor
    FlujoMotor -- "Bearer token" --> Servicio
    Servicio --> Motor
    Motor -- "lee" --> ERP
    Motor -- "lee y escribe" --> Datos
    Motor -- "resultado JSON (X-Token)" --> FlujoRes
    FlujoRes --> Tablas
    FlujoRes -- "omisiones / diferencias" --> Contador
    Agente -- "resumen y escalamientos" --> Contador
```

| Componente | Dónde | Archivo o nombre |
|---|---|---|
| Motor | Repositorio | `retenciones/motor.py`, `formulario350.py`, `conciliacion.py` |
| Adaptadores | Repositorio | `retenciones/adaptadores/` (xls, balance, NetSuite) |
| Orquestación | Repositorio | `retenciones/ejecutar.py` |
| Servicio web | Servidor | `retenciones/servicio.py`, `Dockerfile` |
| Agente | n8n | "Agente de retenciones" |
| Flujo que llama al motor | n8n | "Retenciones: ejecutar motor" |
| Flujo que guarda resultados | n8n | "Retenciones: recibir resultados del motor" |
| Tablas | n8n | `retenciones_consultas`, `retenciones_periodos`, `retenciones_hallazgos`, `retenciones_casillas_350` |

## 2. Ciclo mensual

```mermaid
sequenceDiagram
    autonumber
    participant T as Tarea (cada 2 h, días hábiles)
    participant A as Agente
    participant E as Equipo contable
    participant M as Servicio del motor
    participant R as Flujo recibir resultados
    participant C as Contador

    T->>A: ejecutar ciclo
    A->>A: calendario_retencion (periodo, fecha límite, días hábiles)
    Note over A: Faltan 5 días hábiles o menos
    A->>E: ¿Integraciones e información del mes listas?
    A->>A: guardar estado "preguntado"
    E-->>A: respuesta por correo
    A->>A: clasificar: LISTO / NO LISTO / DUDA
    alt LISTO
        A->>M: POST /ejecutar {cliente, periodo}
        M->>M: leer auxiliar y balance, cruzar, liquidar, informe
        M->>R: resultado JSON
        R->>R: guardar periodo, hallazgos, casillas
        R->>C: correo si hay omisiones o diferencias
        M-->>A: resumen (ok, conciliado, total 350)
        A->>E: confirmación (sin cifras)
        A->>C: resumen y avisos
    else NO LISTO
        A->>E: acuse y fecha del próximo contacto
    else DUDA
        A->>E: pregunta concreta de sí o no
    end
    Note over A,C: Sin respuesta: recordatorio diario y, al tercero o a 1 día del vencimiento, aviso al contador
```

## 3. Estados del seguimiento (tabla `retenciones_consultas`)

```mermaid
stateDiagram-v2
    [*] --> sin_registro
    sin_registro --> preguntado: faltan ≤ 5 días hábiles
    preguntado --> ejecutado: LISTO y motor ok
    preguntado --> no_listo: NO LISTO o motor con error
    preguntado --> preguntado: DUDA o recordatorio
    no_listo --> ejecutado: LISTO y motor ok
    no_listo --> no_listo: recordatorio
    preguntado --> vencido: pasó la fecha límite
    no_listo --> vencido: pasó la fecha límite
    ejecutado --> [*]
    vencido --> [*]
```

## 4. Qué hace el motor en cada ejecución

```mermaid
flowchart TD
    A["Configuración del cliente<br/>+ reglas del año"] --> B["Adaptador: movimientos del periodo"]
    B --> C["Agrupar por comprobante<br/>(solo causaciones con cuenta por pagar)"]
    C --> D["Retenciones practicadas:<br/>base × tarifa = contabilizada"]
    C --> E["Sin retención:<br/>inferir concepto y base mínima"]
    D --> F["ReteIVA y reteICA"]
    E --> F
    F --> G["Autorretenciones<br/>(si el RUT lo indica)"]
    G --> H["Casillas del 350<br/>redondeo a mil"]
    B --> I["Cruce con balance:<br/>cuentas, cifras, saldos finales"]
    H --> J["Fecha límite (calendario)"]
    I --> K["Informe Excel + JSON"]
    J --> K
    K --> L["Envío a n8n (opcional)"]
```

Estados de cada hallazgo: **OK** (coincide), **DIFERENCIA** (practicada con otro valor), **OMISION**
(debía retenerse; se suma al 350) y **REVISAR** (depende de información que la contabilidad no trae: RUT del
tercero, art. 383, combustibles, no contribuyentes).

## 5. Seguridad entre componentes

| Conexión | Protección |
|---|---|
| Agente → servicio del motor | HTTPS + `Authorization: Bearer <MOTOR_TOKEN>`; el servicio valida cliente y periodo y no acepta rutas |
| Motor → flujo de resultados | HTTPS + encabezado `X-Token` (credencial Header Auth propia) |
| Motor → NetSuite | Token-Based Authentication con rol de solo lectura |
| Agente → correo | Destinatarios fijos en las herramientas; el contenido de los correos recibidos es dato, no instrucción |
| Datos del cliente | Solo en el servidor (`/datos`) y en las tablas de n8n; nunca en el repositorio |

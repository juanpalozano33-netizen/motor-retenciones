# Configuración de un cliente

Cada cliente tiene un archivo `<id>.json` en `CLIENTES_DIR` del servidor (por ejemplo `/datos/clientes/empocabal.json`).
El `<id>` es el que usa el agente al llamar al motor: solo minúsculas, números, `-` y `_`.
La plantilla está en `config/cliente_ejemplo_empocabal.json`. **Los archivos reales de clientes no van al repositorio.**

## Identificación y RUT

| Campo | Ejemplo | Para qué sirve |
|---|---|---|
| `cliente` | `"EMPRESA … EMPOCABAL E.S.P.-E.I.C.E."` | Razón social en el informe y en las tablas de n8n |
| `nit` | `"800050603-7"` | Último dígito (sin DV) para la fecha límite; casilla 5 del 350 |
| `actividad_principal` | `"3600"` | Casilla 27 (autorretención especial) |
| `rut.responsabilidades` | `[5, 7, 14, 15, …]` | Referencia; tomar del RUT vigente |
| `rut.autorretenedor` | `true` | Sin `true` no se calculan autorretenciones |
| `rut.gran_contribuyente` | `false` | Referencia para reteIVA |

## Fuente de datos

```json
"fuente": {
  "tipo": "archivo",
  "auxiliar": "/datos/empocabal/{periodo}/auxiliar.xls",
  "puc": "/datos/empocabal/puc.xls",
  "balance": "/datos/empocabal/{periodo}/balance.xls"
}
```

- `tipo`: `archivo` (exportaciones .xls) o `netsuite` (credenciales `NS_*` en el `.env` del servidor).
- `{periodo}` se reemplaza por `AAAA-MM`.
- `balance` activa el cruce del auxiliar contra el balance. Con NetSuite el cruce cuenta por cuenta aún no
  está disponible (ver `MEJORAS.md`).

## Plan de cuentas

| Campo | Contenido |
|---|---|
| `tipos_causacion` | Tipos de comprobante que se revisan: `CP` (auxiliar exportado), `VendBill` (NetSuite) |
| `cuentas_por_pagar` | Prefijos de cuentas por pagar (`2.4.01`): un comprobante se analiza si acredita una de ellas |
| `cuentas_iva_mayor_valor` | Cuentas donde se registra el IVA como mayor costo o gasto |
| `cuenta_reteiva` | Cuenta de reteIVA (casilla 131) |
| `cuenta_reteica` | Cuenta de reteICA |
| `cuentas_rentas_trabajo` | Cuentas de retención por salarios (casilla 93) |
| `cuentas_retencion` | Cada cuenta de retención de renta con su `concepto` y `tarifa` |

Conceptos válidos en `cuentas_retencion` (definidos en `config/reglas_AAAA.json`): `honorarios`, `servicios`,
`aseo_vigilancia`, `software`, `transporte_pasajeros`, `arrendamiento_muebles`, `compras`, `rentas_trabajo`.

## ReteICA

| Campo | Ejemplo |
|---|---|
| `municipio_ica` | `"Santa Rosa de Cabal"` |
| `tarifa_reteica` | `0.005` (5 por mil) |
| `tarifa_reteica_nota` | Fuente o advertencia sobre la tarifa |

## Autorretenciones

```json
"autorretenciones": [
  {"nombre": "Autorretención especial (art. 114-1 E.T.)", "cuentas_base": ["4"],
   "casilla_base": 59, "casilla_retencion": 68, "tarifa": 0.045, "tarifa_confirmada": true},
  {"nombre": "Autorretención por servicios", "cuentas_base": ["4"],
   "casilla_base": 63, "casilla_retencion": 72, "tarifa": 0.025, "tarifa_confirmada": true}
]
```

Base = créditos menos débitos del periodo en las cuentas que empiezan por `cuentas_base`. Si
`tarifa_confirmada` es `false`, el informe lo avisa.

## Clasificación de terceros

| Campo | Uso |
|---|---|
| `persona_juridica_si_contiene` | Palabras que marcan a un tercero como persona jurídica (S.A.S, LTDA, E.S.P…) |
| `posible_no_contribuyente_si_contiene` | Entidades que quedan en REVISAR en lugar de OMISION (sindicatos, universidades, cajas…) |
| `autorretenedores` | Terceros que se tratan como posibles autorretenedores |
| `personas_forzadas` | `{"NOMBRE": "Natural"}` para corregir una clasificación |

## Nómina

```json
"nomina": {"base_por_periodo": {"2026-11": 246733000}}
```

Base de la casilla 77 (rentas de trabajo). No sale de los auxiliares: se toma del reporte de nómina del mes.
Si falta, el informe lo avisa y la casilla queda vacía.

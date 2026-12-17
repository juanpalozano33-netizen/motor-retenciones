# Despliegue del servicio en un servidor propio

El agente de n8n llama a `POST https://<dominio>/ejecutar` con `Authorization: Bearer <MOTOR_TOKEN>`.

1. Servidor Linux pequeño (1 vCPU, 1 GB) con disco cifrado, en Colombia o EE. UU. Acceso solo por SSH con llave.
2. Instalar Docker y Caddy (HTTPS automático). Ejemplo de `Caddyfile`:

   ```
   motor.tudominio.com {
       reverse_proxy 127.0.0.1:8080
   }
   ```

3. Carpeta `/datos` (fuera del repositorio):
   - `/datos/clientes/<cliente>.json`: configuración del cliente con `"fuente"` (NetSuite o rutas de archivos con
     `{periodo}`), `"nomina": {"base_por_periodo": {...}}`, NIT, RUT y tarifas de autorretención.
   - `/datos/<cliente>/<AAAA-MM>/auxiliar.xls` y `balance.xls` si el cliente entrega archivos.
4. Archivo `/datos/.env` (permisos 600): `MOTOR_TOKEN`, `N8N_WEBHOOK_URL`, `N8N_TOKEN` y, si aplica, las cinco
   credenciales `NS_*` de NetSuite.
5. Construir y correr:

   ```bash
   docker build -t motor-retenciones .
   docker run -d --name motor --restart unless-stopped --env-file /datos/.env \
     -v /datos:/datos -p 127.0.0.1:8080:8080 motor-retenciones
   ```

6. Probar: `curl https://motor.tudominio.com/salud`.
7. En n8n, crear la credencial "Token servidor motor" (Header Auth: nombre `Authorization`,
   valor `Bearer <MOTOR_TOKEN>`) y poner la URL en el flujo "Retenciones: ejecutar motor".

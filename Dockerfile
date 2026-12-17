FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY retenciones ./retenciones
COPY config ./config
COPY herramientas ./herramientas
ENV HOST=0.0.0.0 PUERTO=8080 CLIENTES_DIR=/datos/clientes SALIDA_DIR=/datos/salida
USER nobody
EXPOSE 8080
CMD ["python", "-m", "retenciones.servicio"]

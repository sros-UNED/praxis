# 1️⃣ Imagen base de Python
FROM python:3.12-slim

# 2️⃣ Directorio de trabajo dentro del contenedor
WORKDIR /app

# 3️⃣ Copiamos solo requirements.txt primero
COPY requirements.txt .

# 4️⃣ Instalamos dependencias
RUN pip install --no-cache-dir --upgrade pip setuptools wheel \
    && pip install --no-cache-dir -r requirements.txt

# 5️⃣ Copiamos todo el código del backend al contenedor
COPY . .

# 6️⃣ Exponemos el puerto que usará Flask
EXPOSE 5000

# 7️⃣ El arranque aplica las migraciones pendientes y luego cede el paso a
# gunicorn. La aplicación aborta si el esquema está por detrás, así que sin esto
# un despliegue con una migración nueva se queda sin arrancar.
RUN chmod +x /app/docker-entrypoint.sh
ENTRYPOINT ["/app/docker-entrypoint.sh"]
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "4", "--access-logfile", "-", "hello:app"]

# Despliegue en Apache (http://teacherai.clariah.uned.es/)

## Preparación del servidor

### 1. Instalar dependencias en el servidor
```bash
sudo apt update
sudo apt install apache2 python3 python3-pip python3-venv postgresql libapache2-mod-wsgi-py3
sudo a2enmod proxy proxy_http rewrite ssl
```

### 2. Configurar PostgreSQL (opcional, puedes seguir usando SQLite)
```bash
sudo -u postgres createuser -P teacherai
sudo -u postgres createdb -O teacherai teacher_ai
```

### 3. Clonar y configurar el backend
```bash
cd /var/www
sudo git clone <tu-repo> teacherai
cd teacherai/backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 4. Crear archivo .env en el servidor
```bash
cat > /var/www/teacherai/.env << EOF
OPENAI_API_KEY=tu_openai_key
JWT_SECRET_KEY=$(openssl rand -hex 32)
FLASK_DEBUG=False
CORS_ORIGINS=http://teacherai.clariah.uned.es,https://teacherai.clariah.uned.es
DATABASE_URL=sqlite:///instance/teacher_ai.db
EOF
```

### 5. Configurar Apache
```bash
# Copiar configuración
sudo cp /var/www/teacherai/apache-teacherai.conf /etc/apache2/sites-available/teacherai.conf

# Editar rutas si es necesario
sudo nano /etc/apache2/sites-available/teacherai.conf

# Habilitar sitio
sudo a2ensite teacherai.conf
sudo systemctl reload apache2
```

### 6. Construir el frontend
```bash
cd /var/www/teacherai/frontend
npm install
npm run build
```

### 7. Ejecutar el backend (usar systemd para producción)
Crear servicio systemd:
```bash
sudo nano /etc/systemd/system/teacherai.service
```

Contenido:
```
[Unit]
Description=Teacher AI Backend
After=network.target

[Service]
Type=simple
User=www-data
WorkingDirectory=/var/www/teacherai/backend
Environment="PATH=/var/www/teacherai/backend/.venv/bin"
ExecStart=/var/www/teacherai/backend/.venv/bin/gunicorn --workers 4 --bind 127.0.0.1:5000 hello:app
Restart=always

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl enable teacherai
sudo systemctl start teacherai
```

## Funcionamiento

- **Local**: `npm run dev` en frontend usa el proxy de Vite para `/api`
- **Producción**: Apache sirve el frontend y hace proxy de `/api` al backend en puerto 5000
- La app funciona con y sin HTTPS (configurar certificados cuando los tengas)

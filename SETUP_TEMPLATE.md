# Template: Crear Nueva App Derivada de Teacher AI

Esta guíate permite crear una nueva aplicación educativa a partir del esqueleto de Teacher AI.

---

## 📋 Checklist Completa

### Fase 1: Copia y Renombrado
```bash
# 1. Clonar o copiar el proyecto
cp -r teacher-ai mi-nueva-app
cd mi-nueva-app

# 2. Renombrar archivos clave (opcional)
mv README.md README-mi-app.md
```

### Fase 2: Buscar y Reemplazar "Teacher AI" / "teacher-ai"

**Ejecuta estos reemplazos en todo el código (case-sensitive):**

```bash
# Buscar referencias al nombre original
grep -r "teacher-ai" --include="*.py" --include="*.tsx" --include="*.ts" --include="*.yml" --include="*.md" .

# Reemplazar (ajusta según tu nuevo nombre)
find . -type f \
  -name "*.py" -o -name "*.tsx" -o -name "*.ts" -o -name "*.yml" -o -name "*.md" \
  -exec sed -i 's/teacher-ai/mi-nueva-app/g' {} \;

find . -type f \
  -name "*.py" -o -name "*.tsx" -o -name "*.ts" -o -name "*.yml" -o -name "*.md" \
  -exec sed -i 's/Teacher AI/Mi Nueva App/g' {} \;
```

**Archivos que CONTIENEN "teacher-ai" y REQUIEREN reemplazo:**
- `docker-compose.yml` → nombres de imágenes y proyecto
- `backend/hello.py` → mensajes y nombre app
- `frontend/package.json` → nombre
- `frontend/index.html` → título
- `frontend/src/pages/css/` → colores/branding
- `frontend/src/infrastructure/components/nav/Header.tsx` → logo y título
- `README.md` → descripción

### Fase 3: Modificar Prompts de IA (Lo más importante)

Los prompts definen el comportamiento de la IA. Remplaza el contenido de `backend/prompts/`:

**Ejemplo - Modificar `exercise_correction.txt`:**
```text
You are an English teacher for Spanish students...
→ Cambiar a: "You are a [MATERIA] teacher for [ALUMNOS]..."
```

**Modificar prompts según tu needs:**
- `introduction.txt` → Saludo inicial
- `correction.txt` → Formato de corrección
- `exercises.txt` → Cómo generar ejercicios
- `evaluation.txt` → Cómo evaluar
- `exercise_correction.txt` → Corrección detallada

### Fase 4: Ajustar Variables de Entorno

Crear `.env` en la raíz:

```bash
JWT_SECRET_KEY=$(openssl rand -hex 32)
OPENAI_API_KEY=sk-proj-tu_clave
FLASK_DEBUG=False
CORS_ORIGINS=http://localhost:8080,https://midominio.com

# Si usas PostgreSQL (opcional, puedes seguir con SQLite)
# POSTGRES_USER=miapp
# POSTGRES_PASSWORD=password_seguro
# POSTGRES_DB=miapp_db

# Frontend
VITE_BACKEND_URL=http://localhost:5000

# Puertos (cambiar si hay conflicto)
BACKEND_PORT=5000
FRONTEND_PORT=8080
```

**Nota:** Si mantienes SQLite, NO necesitas variables de PostgreSQL.

### Fase 5: Cambiar Modelos de Base de Datos (si es necesario)

Si tu app necesita campos diferentes, edita `backend/models/database.py`:

```python
class User(Base):
    __tablename__ = 'users'
    # Añadir campos
    grade_level = Column(String(50))  # Ej: "3rd grade"
    school = Column(String(255))
```

**Después de modificar modelos:**
```bash
# Reconstruir imágenes
docker-compose build

# O si es un cambio en local:
cd backend && source .venv/bin/activate && python -c "from models.database import init_db; init_db()"
```

### Fase 6: Modificar Frontend (Texto, Estilos, Rutas)

#### Cambiar textos y mensajes
Buscar en `frontend/src/`:
- Mensajes de bienvenida (`introduction` responses)
- Botones y labels
- Títulos de páginas

#### Cambiar colores/branding
Editar `frontend/src/pages/css/`:
- `index.css` → colores globales
- `exercises.css` → estilos de ejercicios
- `login.css` → estilos de login

#### Modificar routing (si cambias páginas)
Editar `frontend/src/main.tsx`:
```tsx
const router = createBrowserRouter([
  { path: '/nueva-ruta', element: <NuevaPagina /> },
  // ...
])
```

#### Cambiar favicon/logo
- `frontend/public/` → favicon.ico, logo.svg
- `frontend/index.html` → título y meta tags

### Fase 7: Ajustar Docker y Nginx (opcional)

**Si cambias el nombre de la app:**
- `docker-compose.yml` → nombres de servicio e imágenes
- `frontend/Dockerfile` → `COPY nginx.conf` puede necesitar ajustes
- `apache-teacherai.conf` → `ServerName` y rutas

**Reconstruir imágenes:**
```bash
docker-compose build --no-cache
```

### Fase 8: Probar Localmente

```bash
# Limpiar y levantar
docker-compose down -v
docker-compose up --build

# O en desarrollo sin Docker:
# Terminal 1: Backend
cd backend && source .venv/bin/activate && python hello.py

# Terminal 2: Frontend
cd frontend && npm run dev
```

**Checklist de pruebas:**
- [ ] Registro/Login funcionan
- [ ] Crear curso (si es app de profesor)
- [ ] Generar ejercicio
- [ ] Corregir ejercicio (IA responde)
- [ ] Guardar sesión
- [ ] Ver estadísticas
- [ ] Exportar PDF (si aplica)

### Fase 9: Desplegar a Producción

Ver guía en `deploy-apache.md` adaptando:
- Nombre del proyecto
- Dominio
- Puerto (si no es 8080)
- Variables de entorno de producción

---

## 📍 Archivos Críticos a Modificar

| Archivo | Qué cambiar | Importancia |
|---------|-------------|-------------|
| `backend/prompts/*.txt` | Comportamiento IA | **ALTA** |
| `backend/models/database.py` | Esquema BD | **ALTA** (si cambia) |
| `frontend/src/main.tsx` | Rutas y páginas | MEDIA |
| `frontend/src/pages/css/*.css` | Estilos y colores | BAJA |
| `frontend/index.html` | Título y favicon | BAJA |
| `docker-compose.yml` | Nombres y puertos | MEDIA |
| `.env` | Claves y configuración | **ALTA** |

---

## 🚀 Comandos Útiles

```bash
# Rebuild total
docker-compose build --no-cache

# Resetear BD (CUIDADO: borra datos)
docker-compose down -v
docker-compose up -d

# Ver logs
docker-compose logs -f backend

# Acceder a BD PostgreSQL (si la usas)
docker-compose exec postgres psql -U teacherai -d teacher_ai

# Acceder a BD SQLite (si usas SQLite)
docker-compose exec backend sqlite3 /app/instance/teacher_ai.db

# Consola interactiva Python en backend
docker-compose exec backend python -c "from models.database import SessionLocal; ..."
```

---

## ⚠️ Errores Comunes y Soluciones

| Error | Causa | Solución |
|-------|--------|----------|
| `duplicate key value violates unique constraint` | BD existente con tablas creadas | `docker-compose down -v` |
| `PORT 5000 already in use` | Proceso colgado | `lsof -ti:5000 \| xargs kill -9` |
| OpenAI devuelve error | Clave no configurada o gastada | Verificar `OPENAI_API_KEY` en `.env` |
| Frontend no conecta | CORS mal configurado | Añadir dominio a `CORS_ORIGINS` |
| `JWT_SECRET_KEY is required` | Variable faltante | Generar con `openssl rand -hex 32` |
| Imagen no actualiza | Docker cache | `docker-compose build --no-cache` |

---

## 📦 Estructura de Tags en DockerHub

Se recomienda usar:
- `latest` → última versión estable (para despliegue)
- `v1.0.0`, `v1.1.0` → versiones específicas

```bash
docker tag mi-app-backend:latest username/mi-app-backend:v1.0.0
docker tag mi-app-frontend:latest username/mi-app-frontend:v1.0.0
docker push username/mi-app-backend:v1.0.0
docker push username/mi-app-frontend:v1.0.0
```

---

## ✅ Lista de Verificación Final

Antes de desplegar a producción:

- [ ] Variables de entorno de producción listas (`.env.production`)
- [ ] Dominios configurados en `CORS_ORIGINS`
- [ ] Certificado SSL (Let's Encrypt) configurado
- [ ] Docker imágenes subidas a DockerHub con tags correctos
- [ ] `docker-compose.yml` actualizado con nombres correctos
- [ ] Apache/Nginx configurado para proxy
- [ ] Backup de BD planificado
- [ ] Monitoreo/logs configurados
- [ ] prueba de registro/login completa

---

**¿Preguntas?** Revisa `ARCHITECTURE.md` para entender el diseño técnico.

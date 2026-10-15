# Arquitectura de Teacher AI

## Visión General
Aplicación full-stack para gestión y corrección de ejercicios de inglés usando IA.

```
┌─────────────┐     ┌──────────────┐     ┌──────────────┐     ┌─────────┐
│   Frontend   │────▶│   Backend    │────▶│   OpenAI     │     │   DB    │
│  (React)     │     │  (Flask)     │     │     API      │     │(Postgre/│
│  8080/80     │     │  5000        │     │              │     │ SQLite) │
└─────────────┘     └──────────────┘     └──────────────┘     └─────────┘
```

---

## Stack Tecnológico

### Frontend
- **React 19** + **TypeScript**
- **Vite 6** (dev server + build)
- **React Router 7** (navegación)
- **Ant Design 5** (componentes UI)
- **Axios/fetch** (peticiones HTTP)

### Backend
- **Python 3.12**
- **Flask 3.1** (API REST)
- **SQLAlchemy 2.0** (ORM)
- **Gunicorn** (servidor WSGI producción)
- **psycopg2-binary** (PostgreSQL driver)

### Base de Datos
- **PostgreSQL 16** (producción)
- **SQLite** (desarrollo local)
- **SQLAlchemy ORM** con modelos:
  - `User` (profesor/alumno)
  - `Course` (cursos)
  - `CourseEnrollment` (matrículas)
  - `ExerciseSession` (sesiones de ejercicios)
  - `SessionExercise` (ejercicios individuales con corrección)

### IA & Servicios Externos
- **OpenAI API** (corrección y generación de ejercicios)
- **ReportLab** (generación de PDFs de informes)

### Infraestructura
- **Docker** + **Docker Compose**
- **Nginx** (reverse proxy + static files)
- **Apache** (producción como proxy inverso)
- **Git** (control de versiones)

---

## Estructura de Directorios

```
teacher-ai/
├── backend/
│   ├── hello.py                    # Punto de entrada (python hello.py / gunicorn hello:app)
│   ├── app.py                      # create_app(): Flask, CORS y registro de blueprints
│   ├── config.py                   # Configuración desde .env (servidor y LLM)
│   ├── api/                        # Rutas HTTP (blueprints)
│   │   ├── common.py               # token_required, teacher_required, db_session
│   │   ├── auth_routes.py          # /api/auth/*
│   │   ├── course_routes.py        # cursos, matrículas, estadísticas
│   │   ├── session_routes.py       # sesiones de ejercicios
│   │   ├── report_routes.py        # exportación PDF
│   │   └── ai_routes.py            # corrección, ejercicios, evaluación (requieren token)
│   ├── teaching/tasks.py           # Tareas pedagógicas (núcleo reutilizable por el agente)
│   ├── llm/client.py               # Cliente único LLM (OpenAI / Ollama / Together), modo JSON
│   ├── prompts/*.txt               # Prompts de sistema (solo en servidor)
│   ├── models/database.py          # Modelos SQLAlchemy
│   ├── services/                   # Lógica de BD (auth, cursos, sesiones) e informes PDF
│   ├── tests/test_api.py           # Tests (python -m unittest discover -s tests)
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── main.tsx                # Punto de entrada React
│   │   ├── domain/
│   │   │   ├── models/             # Tipos/Interfaces TypeScript
│   │   │   ├── services/           # Lógica de negocio (auth, connection)
│   │   │   └── util/               # Constantes, helpers
│   │   ├── infrastructure/
│   │   │   ├── controllers/        # Controladores (MVP Presenter)
│   │   │   ├── views/              # Componentes de vista puros
│   │   │   ├── models/             # Modelos de datos para UI
│   │   │   └── components/         # Componentes reutilizables
│   │   ├── pages/                  # Páginas (Login, Dashboard, App)
│   │   └── infrastructure.css/
│   ├── public/
│   ├── package.json
│   ├── vite.config.ts
│   ├── Dockerfile                  # Imagen frontend (multi-stage)
│   └── nginx.conf                  # Configuración nginx para prod
├── .env                            # Variables entorno (NO en git)
├── .env.example                    # Ejemplo de variables
├── docker-compose.yml              # Orquestación local/producción
├── .dockerignore                   # Archivos excluidos del build
├── apache-teacherai.conf           # Config Apache para producción
├── deploy-apache.md                # Guía de despliegue
└── README.md                       # Documentación usuario
```

---

## Flujo de Datos

### 1. Autenticación
```
Login Form → POST /api/auth/login 
  → Verificar password (bcrypt)
  → Generar JWT token
  → Guardar en localStorage
  → Redirigir a /introduction
```

### 2. Ejercicio de Escritura
```
Estudiante escribe texto → POST /api/correction
  → Backend envía texto a OpenAI
  → Recibe corrección JSON
  → Guarda sesión en BD
  → Frontend muestra corrección paso a paso
```

### 3. Generación de Ejercicios
```
Estudiante pide más ejercicios → POST /api/exercises
  → Backend envía contexto a OpenAI
  → Recibe array de ejercicios
  → Frontend los renderiza como formularios
```

### 4. Guardado de Sesión
```
Estudiante responde → POST /api/exercises/session
  → Guarda sesión + ejercicios individuales
  → Calcula puntuación
  → Actualiza progreso del estudiante
```

---

## Patrones de Diseño

### Backend
- **Servicio Layer**: `services/` separa lógica de negocio de rutas
- **Repository Pattern**: Acceso a BD encapsulado en modelos
- **Dependency Injection**: `SessionLocal()` inyectado en funciones

### Frontend
- **MVP (Model-View-Presenter)**:
  - `models/` → estado y datos
  - `views/` → componentes puros (solo UI)
  - `controllers/` → lógica de presentación
- **Custom Hooks**: `useAuth`, `useFetch`
- **Context API**: `AuthProvider` para estado global

---

## Configuración de Entorno

### Variables de Entorno Obligatorias
```bash
JWT_SECRET_KEY        # Clave para tokens (min 32 chars)
OPENAI_API_KEY        # Clave de OpenAI
FLASK_DEBUG           # True/False
CORS_ORIGINS          # Dominios permitidos (coma-separada)
POSTGRES_USER         # Usuario PostgreSQL (si usas PG)
POSTGRES_PASSWORD     # Contraseña PostgreSQL
POSTGRES_DB           # Nombre BD
VITE_BACKEND_URL      # URL del backend (frontend)
```

---

## Decisiones Técnicas

### ¿Por qué Flask y no FastAPI?
- Simplicidad y madurez (estabilidad)
- CORS fácil con `flask_cors`
- Ya estaba implementado

### ¿Por qué SQLite en desarrollo?
- No requiere servidor externo
- Fácil de resetear (`instance/` se borra)
- Compatible con PostgreSQL (misma API SQLAlchemy)

### ¿Por qué Docker multi-stage frontend?
- Imagen final ligera (~60MB vs ~1GB Node)
- Nginx sirve estáticos óptimamente
- No expone secrets de build

### ¿Por qué Rutas Relativas en Frontend?
- Funciona en local (proxy Vite) y producción (Apache/Nginx)
- No requiere rebuild al cambiar dominio
- Ej: `/api/auth/login` en lugar de `http://localhost:5000/...`

---

## Endpoints API

### Autenticación
- `POST /api/auth/register`
- `POST /api/auth/login`
- `GET  /api/auth/me`

### Cursos
- `GET  /api/courses/list`
- `POST /api/courses` (crear)
- `PUT  /api/courses/<id>`
- `DELETE /api/courses/<id>`
- `POST /api/courses/enroll`

### Ejercicios
- `POST /api/correction`
- `POST /api/exercises` (generar)
- `POST /api/exercises/session` (guardar)
- `GET  /api/exercises/session/<id>`
- `GET  /api/exercises/stats`

### IA
- `POST /api/introduction`
- `POST /api/evaluation`

---

## Despliegue

### Producción (Apache)
1. Copiar `docker-compose.yml` y `.env` al servidor
2. Configurar Apache (ver `apache-teacherai.conf`)
3. `docker-compose pull && docker-compose up -d`
4. Certificado SSL con Certbot

### Desarrollo Local
```bash
# Backend
cd backend && source .venv/bin/activate && python hello.py

# Frontend
cd frontend && npm run dev
```

---

## Puntos de Extensión

Para crear una nueva app derivada:
1. **Cambiar prompts** en `backend/prompts/` (texto específico de la materia)
2. **Modificar modelos** en `backend/models/database.py` si necesitas otras entidades
3. **Ajustar frontend**: textos, colores, logos en `frontend/src/`
4. **Variables de entorno**: agregar si hay nuevas dependencias
5. **Docker**: tags de imágenes deben ser únicos

---

## Troubleshooting

| Problema | Solución |
|----------|----------|
| Error "port already in use" | `lsof -ti:5000 \| xargs kill -9` |
| Base de datos corrupta | `docker-compose down -v` (borra volumenes) |
| OpenAI falla | Verificar `OPENAI_API_KEY` en `.env` |
| Frontend no actualiza | `docker-compose build frontend` (si usas Docker) |

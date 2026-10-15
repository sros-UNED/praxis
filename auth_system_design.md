# Sistema de Autenticación y Gestión de Cursos - Diseño

## Visión General

La aplicación será un sistema de gestión de ejercicios donde:
- Los **profesores** pueden crear cursos, gestionar alumnos y ver informes de progreso
- Los **alumnos** pueden practicar, recuperar sesiones y ver su historial

---

## Modelo de Datos

### Tabla: users (Usuarios)
| Campo | Tipo | Descripción |
|-------|------|-------------|
| id | INTEGER (PK) | ID único |
| email | TEXT (UNIQUE) | Email del usuario |
| password_hash | TEXT | Contraseña hasheada |
| name | TEXT | Nombre del usuario |
| role | TEXT | "teacher" o "student" |
| created_at | DATETIME | Fecha de creación |

### Tabla: courses (Cursos)
| Campo | Tipo | Descripción |
|-------|------|-------------|
| id | INTEGER (PK) | ID único |
| name | TEXT | Nombre del curso |
| description | TEXT | Descripción opcional |
| teacher_id | INTEGER (FK) | ID del profesor que crea el curso |
| created_at | DATETIME | Fecha de creación |

### Tabla: course_enrollments (Inscripciones)
| Campo | Tipo | Descripción |
|-------|------|-------------|
| id | INTEGER (PK) | ID único |
| course_id | INTEGER (FK) | ID del curso |
| student_id | INTEGER (FK) | ID del alumno |
| enrolled_at | DATETIME | Fecha de inscripción |

### Tabla: exercise_sessions (Sesiones de Ejercicios)
| Campo | Tipo | Descripción |
|-------|------|-------------|
| id | INTEGER (PK) | ID único |
| user_id | INTEGER (FK) | ID del alumno |
| course_id | INTEGER (FK, NULL) | ID del curso (opcional) |
| topic | TEXT | Tema del ejercicio |
| score | REAL | Puntuación obtenida (0-100) |
| exercise_type | TEXT | Tipo de ejercicio |
| responses | TEXT (JSON) | Respuestas del alumno |
| created_at | DATETIME | Fecha de realización |

---

## Diagrama de Arquitectura

```mermaid
graph TB
    subgraph Frontend
        UI[React - Páginas]
        Auth[Gestión Auth]
        API[Cliente API]
    end
    
    subgraph Backend
        Routes[Routes /hello.py]
        AuthS[Servicio Auth]
        CourseS[Servicio Cursos]
        ExerciseS[Servicio Ejercicios]
        DB[(SQLite DB)]
    end
    
    subgraph BaseDeDatos
        T1[users]
        T2[courses]
        T3[course_enrollments]
        T4[exercise_sessions]
    end
    
    UI --> Auth
    UI --> API
    API --> Routes
    Routes --> AuthS
    Routes --> CourseS
    Routes --> ExerciseS
    AuthS --> DB
    CourseS --> DB
    ExerciseS --> DB
    DB --> T1
    DB --> T2
    DB --> T3
    DB --> T4
```

---

## Flujo de Autenticación

```mermaid
sequenceDiagram
    participant U as Usuario
    participant F as Frontend
    participant B as Backend
    participant DB as SQLite
    
    U->>F: Registrarse
    F->>B: POST /api/auth/register
    B->>DB: Crear usuario
    DB-->>B: Usuario creado
    B-->>F: JWT Token
    F->>U: Login exitoso
    
    U->>F: Iniciar sesión
    F->>B: POST /api/auth/login
    B->>DB: Verificar credenciales
    DB-->>B: Usuario válido
    B-->>F: JWT Token + datos usuario
    F->>U: Sesión iniciada
```

---

## Flujo de Cursos

```mermaid
sequenceDiagram
    participant P as Profesor
    participant F as Frontend
    participant B as Backend
    participant DB as SQLite
    
    P->>F: Crear curso
    F->>B: POST /api/courses
    B->>DB: Insertar curso
    DB-->>B: Curso creado
    B-->>F: Datos del curso
    
    P->>F: Añadir alumno
    F->>B: POST /api/courses/:id/enroll
    B->>DB: Insertar enrollment
    DB-->>B: Alumno añadido
    B-->>F: Confirmación
    
    P->>F: Ver informes
    F->>B: GET /api/courses/:id/students
    B->>DB: Obtener alumnos + notas
    DB-->>B: Lista de alumnos con progreso
    B-->>F: Datos para tabla
```

---

## Endpoints de la API

### Autenticación
- POST /api/auth/register - Registro de usuario
- POST /api/auth/login - Inicio de sesión
- GET /api/auth/me - Obtener usuario actual

### Cursos (solo profesores)
- POST /api/courses - Crear curso
- GET /api/courses - Listar mis cursos
- PUT /api/courses/:id - Editar curso
- DELETE /api/courses/:id - Eliminar curso
- POST /api/courses/:id/enroll - Añadir alumno
- DELETE /api/courses/:id/enroll/:student_id - Eliminar alumno
- GET /api/courses/:id/students - Ver alumnos y sus notas

### Ejercicios (todos los usuarios)
- POST /api/exercises/session - Guardar resultado de ejercicio
- GET /api/exercises/sessions - Ver mis sesiones anteriores

---

## Tecnologías a Usar

- Backend: Flask (Python) -现有的 hello.py 扩展
- Base de datos: SQLite con SQLAlchemy
- Auth: JWT (PyJWT) + bcrypt para contraseñas
- Frontend: React -现有的组件扩展

---

## Siguiente Paso

Una vez aprobado este diseño, la implementación seguirá este orden:
1. Extender backend con modelos de base de datos
2. Crear endpoints de autenticación
3. Crear endpoints de cursos
4. Modificar frontend para flujo de login
5. Crear dashboard de profesor
6. Crear dashboard de alumno
7. Añadir persistencia de ejercicios
# Caso de Uso del Profesor - teacher.ai

## 1. Registro e Inicio de Sesión

### 1.1 Registro de Nuevo Usuario (Profesor)
**Actor:** Profesor (usuario no registrado)  
**Precondición:** El usuario no tiene cuenta en el sistema  
**Flujo Principal:**
1. El usuario accede a la página de registro
2. Introduce su nombre, email y contraseña
3. El sistema valida que el email no esté registrado
4. El sistema crea la cuenta con rol "teacher"
5. El sistema inicia sesión automáticamente
6. El usuario es redirigido al Dashboard del Profesor

**Variantes:**
- **V1.1.1:** Email ya registrado → Mostrar mensaje de error, solicitar email diferente
- **V1.1.2:** Contraseña muy corta (< 8 caracteres) → Mostrar mensaje de error, solicitar contraseña válida
- **V1.1.3:** Campos vacíos → Mostrar mensaje de error, destacar campos obligatorios

### 1.2 Inicio de Sesión
**Actor:** Profesor (usuario registrado)  
**Precondición:** El usuario tiene cuenta en el sistema  
**Flujo Principal:**
1. El usuario accede a la página de login
2. Introduce email y contraseña
3. El sistema valida las credenciales
4. El sistema genera un token JWT
5. El usuario es redirigido al Dashboard del Profesor

**Variantes:**
- **V1.2.1:** Credenciales incorrectas → Mostrar mensaje de error, permanecer en login
- **V1.2.2:** Usuario no encontrado → Mostrar mensaje de error genérico
- **V1.2.3:** Token expirado durante la sesión → Redirigir a login automáticamente

### 1.3 Cierre de Sesión
**Actor:** Profesor autenticado  
**Flujo Principal:**
1. El usuario hace clic en "Cerrar Sesión"
2. El sistema elimina el token JWT del cliente
3. El usuario es redirigido a la página de login

---

## 2. Gestión de Cursos

### 2.1 Crear un Nuevo Curso
**Actor:** Profesor autenticado  
**Precondición:** El profesor ha iniciado sesión  
**Flujo Principal:**
1. El profesor hace clic en "Crear Curso"
2. El sistema muestra un formulario con:
   - Nombre del curso (obligatorio)
   - Descripción del curso (opcional)
3. El profesor completa los datos
4. El profesor hace clic en "Guardar"
5. El sistema crea el curso y lo associa al profesor
6. El sistema muestra el curso en la lista de cursos del profesor

**Variantes:**
- **V2.1.1:** Nombre de curso vacío → Mostrar mensaje de error
- **V2.1.2:** Nombre de curso ya existente → Mostrar mensaje de error, solicitar nombre diferente

### 2.2 Ver Mis Cursos
**Actor:** Profesor autenticado  
**Flujo Principal:**
1. El profesor accede a "Mis Cursos" desde el Dashboard
2. El sistema muestra lista de cursos creados por el profesor
3. Para cada curso, se muestra: nombre, descripción, número de alumnos inscritos, fecha de creación

### 2.3 Editar un Curso
**Actor:** Profesor autenticado  
**Precondición:** El curso existe y pertenece al profesor  
**Flujo Principal:**
1. El profesor selecciona un curso
2. El profesor hace clic en "Editar"
3. El sistema muestra el formulario con los datos actuales
4. El profesor modifica los campos deseados
5. El profesor hace clic en "Guardar"
6. El sistema actualiza el curso

### 2.4 Eliminar un Curso
**Actor:** Profesor autenticado  
**Precondición:** El curso existe y pertenece al profesor  
**Flujo Principal:**
1. El profesor selecciona un curso
2. El profesor hace clic en "Eliminar"
3. El sistema solicita confirmación
4. El profesor confirma la acción
5. El sistema elimina el curso y todas las inscripciones asociadas

**Variantes:**
- **V2.4.1:** Curso con alumnos inscritos → Mostrar advertencia, permitir eliminar o cancelar

### 2.5 Ver Alumnos Inscritos en un Curso
**Actor:** Profesor autenticado  
**Precondición:** El curso existe y tiene alumnos  
**Flujo Principal:**
1. El profesor selecciona un curso
2. El profesor hace clic en "Ver Alumnos"
3. El sistema muestra la lista de alumnos inscritos:
   - Nombre
   - Email
   - Fecha de inscripción
   - Última actividad

---

## 3. Informes y Estadísticas (Funcionalidad Principal)

### 3.1 Ver Dashboard de Estadísticas
**Actor:** Profesor autenticado  
**Precondición:** El profesor ha iniciado sesión  
**Flujo Principal:**
1. El profesor accede al Dashboard del Profesor
2. El sistema muestra una vista general con:
   - Total de cursos creados
   - Total de alumnos inscritos
   - Total de sesiones completadas en todos los cursos
   - Media de puntuación global
   - Lista de cursos con resumen de actividad reciente

### 3.2 Generar Informe de un Curso Completo
**Actor:** Profesor autenticado  
**Precondición:** El curso existe y tiene al menos un alumno  
**Flujo Principal:**
1. El profesor selecciona un curso
2. El profesor hace clic en "Generar Informe"
3. El sistema muestra estado de carga
4. El sistema recopila todos los datos del curso:
   - Lista de alumnos inscritos
   - Número de sesiones por alumno
   - Puntuaciones medias por alumno
   - Tendencias de mejora
   - Errores más frecuentes en el curso
5. El sistema genera y muestra el informe con:
   - Resumen ejecutivo del curso
   - Tabla de alumnos con sus estadísticas
   - Gráfico de evolución de puntuaciones
   - Errores gramaticales más comunes
   - Recomendaciones generales

**Variantes:**
- **V3.2.1:** Curso sin alumnos → Mostrar mensaje informativo
- **V3.2.2:** Curso con muchas sesiones (> 1000) → Generar informe resumido

### 3.3 Generar Informe de un Alumno Específico
**Actor:** Profesor autenticado  
**Precondición:** El alumno está inscrito en un curso del profesor  
**Flujo Principal:**
1. El profesor accede a un curso
2. El profesor selecciona un alumno de la lista
3. El profesor hace clic en "Ver Informe del Alumno"
4. El sistema muestra el informe detallado del alumno:
   - Nombre y email del alumno
   - Curso(s) en los que está inscrito
   - Número total de redacciones escritas
   - Puntuación media
   - Historial de sesiones con fechas y puntuaciones
   - Evolución temporal de puntuaciones (gráfico)
   - Errores más frecuentes del alumno
   - Tema/tipo de redacciones más practicadas
   - Nivel estimado según CEFR
   - Recomendaciones personalizadas

### 3.4 Filtrar Informe por Fecha
**Actor:** Profesor autenticado  
**Precondición:** Existe un informe generado  
**Flujo Principal:**
1. El profesor selecciona rango de fechas (fecha inicio - fecha fin)
2. El sistema filtra los datos según el rango seleccionado
3. El sistema actualiza el informe con los datos filtrados

**Variantes:**
- **V3.4.1:** Rango de fechas sin datos → Mostrar mensaje informativo

### 3.5 Exportar Informe
**Actor:** Profesor autenticado  
**Precondición:** Existe un informe generado  
**Flujo Principal:**
1. El profesor hace clic en "Exportar"
2. El sistema ofrece opciones de formato:
   - PDF
   - CSV
3. El profesor selecciona el formato
4. El sistema descarga el archivo

---

## 4. Comparativa de Alumnos

### 4.1 Comparar Alumnos en un Curso
**Actor:** Profesor autenticado  
**Precondición:** El curso tiene más de un alumno  
**Flujo Principal:**
1. El profesor accede a un curso
2. El profesor hace clic en "Comparar Alumnos"
3. El sistema muestra una tabla comparativa con:
   - Nombre del alumno
   - Puntuación media
   - Número de sesiones
   - Nivel CEFR estimado
4. El sistema permite ordenar por cualquier columna

### 4.2 Ver Ranking de Alumnos
**Actor:** Profesor autenticado  
**Precondición:** El curso tiene más de un alumno  
**Flujo Principal:**
1. El profesor accede a un curso
2. El profesor hace clic en "Ranking"
3. El sistema muestra el ranking ordenado por puntuación:
   - Posición
   - Nombre del alumno
   - Puntuación media
   - Número de sesiones

---

## 5. Alertas y Notificaciones

### 5.1 Ver Alumnos Inactivos
**Actor:** Profesor autenticado  
**Precondición:** El curso tiene alumnos  
**Flujo Principal:**
1. El profesor accede a un curso
2. El sistema muestra automáticamente una sección de "Alumnos Inactivos"
3. Lista de alumnos que no han tenido actividad en los últimos 7 días
4. El profesor puede enviar recordatorio (funcionalidad futura)

### 5.2 Ver Alumnos con Difficultades
**Actor:** Profesor autenticado  
**Precondición:** El curso tiene alumnos  
**Flujo Principal:**
1. El profesor accede a un curso
2. El sistema muestra automáticamente una sección de "Alumnos con Dificultades"
3. Lista de alumnos con puntuación media inferior a 5
4. El sistema sugiere recomendaciones específicas

---

## 6. Casos de Error y Manejo de Excepciones

### 6.1 Error al Generar Informe
**Actor:** Profesor autenticado  
**Precondición:** El sistema no puede generar el informe  
**Flujo Principal:**
1. El sistema detecta un error al generar el informe
2. El sistema muestra mensaje de error
3. El sistema ofrece opción de reintentar
4. Si persiste, sugiere contactar al administrador

### 6.2 Token de Sesión Expirado
**Actor:** Profesor autenticado  
**Precondición:** El token JWT ha expirado  
**Flujo Principal:**
1. El sistema detecta token expirado al hacer una petición
2. El sistema redirige a la página de login
3. El sistema muestra mensaje de "Sesión expirada"

### 6.3 Acceso denegado a datos de otro profesor
**Actor:** Profesor autenticado  
**Precondición:** El profesor intenta acceder a un curso que no le pertenece  
**Flujo Principal:**
1. El sistema detecta que el curso no pertenece al profesor
2. El sistema muestra mensaje de acceso denegado
3. El sistema redirige al dashboard del profesor

---

## 7. Diagrama de Flujo General

```
┌─────────────────┐
│    Registro     │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│     Login       │
└────────┬────────┘
         │
         ▼
┌─────────────────────────────────┐
│      Dashboard del Profesor      │
├───────────────┬─────────────────┤
│               │                 │
▼               ▼                 ▼
┌───────────┐ ┌───────────┐ ┌───────────────┐
│  Crear    │ │  Ver      │ │   Informes    │
│  Cursos   │ │  Cursos   │ │   y Estadís-   │
│           │ │           │ │   ticas        │
└─────┬─────┘ └─────┬─────┘ └───────┬───────┘
      │            │               │
      │            ▼               │
      │    ┌───────────────┐        │
      │    │ Editar/       │        │
      │    │ Eliminar      │        │
      │    └───────┬───────┘        │
      │            │                │
      │            ▼                │
      │    ┌───────────────┐        │
      │    │ Ver Alumnos  │        │
      │    └───────┬───────┘        │
      │            │                │
      └────────────┴────────────────┘
                   │
                   ▼
         ┌─────────────────┐
         │  Generar Informe│
         ├─────────────────┤
         │                 │
         ▼                 ▼
   ┌───────────┐   ┌───────────┐
   │  Curso    │   │  Alumno   │
   │  Completo │   │  Específi- │
   │           │   │   co      │
   └─────┬─────┘   └─────┬─────┘
         │               │
         └───────┬───────┘
                 │
                 ▼
         ┌─────────────────┐
         │  Exportar PDF/  │
         │  CSV            │
         └─────────────────┘
```

---

## 8. Resumen de Endpoints de API Utilizados

| Acción | Endpoint | Método | Auth |
|--------|----------|--------|------|
| Registro | `/api/auth/register` | POST | No |
| Login | `/api/auth/login` | POST | No |
| Mi perfil | `/api/auth/me` | GET | Sí |
| Crear curso | `/api/courses` | POST | Sí |
| Ver mis cursos | `/api/courses` | GET | Sí |
| Editar curso | `/api/courses/{id}` | PUT | Sí |
| Eliminar curso | `/api/courses/{id}` | DELETE | Sí |
| Ver alumnos de un curso | `/api/courses/{id}/students` | GET | Sí |
| Inscribir alumno | `/api/courses/{id}/enroll` | POST | Sí |
| Desinscribir alumno | `/api/courses/{id}/enroll/{student_id}` | DELETE | Sí |
| Ver sesiones de un curso | `/api/sessions?course_id={id}` | GET | Sí |
| Ver estadísticas de un curso | `/api/courses/{id}/stats` | GET | Sí |
| Ver informe de un alumno | `/api/students/{id}/report` | GET | Sí |
| Ver sesiones de un alumno | `/api/sessions?student_id={id}` | GET | Sí |

---

## 9. Diferencias Clave con el Alumno

| Feature | Alumno | Profesor |
|---------|--------|----------|
| Práctica de redacciones | ✅ Sí | ❌ No |
| Corrección con IA | ✅ Sí | ❌ No |
| Resolución de ejercicios | ✅ Sí | ❌ No |
| Crear cursos | ❌ No | ✅ Sí |
| Ver informes de otros | ❌ No | ✅ Sí |
| Gestión de alumnos | ❌ No | ✅ Sí |
| Estadísticas globales | ❌ Solo propias | ✅ Todos los cursos |

---

*Documento generado para el proyecto teacher.ai - Caso de Uso del Profesor*
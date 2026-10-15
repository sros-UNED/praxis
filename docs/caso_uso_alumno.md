# Caso de Uso del Alumno - teacher.ai

## 1. Registro e Inicio de Sesión

### 1.1 Registro de Nuevo Usuario
**Actor:** Alumno (usuario no registrado)  
**Precondición:** El usuario no tiene cuenta en el sistema  
**Flujo Principal:**
1. El usuario accede a la página de registro
2. Introduce su nombre, email y contraseña
3. El sistema valida que el email no esté registrado
4. El sistema crea la cuenta con rol "student"
5. El sistema inicia sesión automáticamente
6. El usuario es redirigido al Dashboard del Alumno

**Variantes:**
- **V1.1.1:** Email ya registrado → Mostrar mensaje de error, solicitar email diferente
- **V1.1.2:** Contraseña muy corta (< 8 caracteres) → Mostrar mensaje de error, solicitar contraseña válida
- **V1.1.3:** Campos vacíos → Mostrar mensaje de error, destacar campos obligatorios

### 1.2 Inicio de Sesión
**Actor:** Alumno (usuario registrado)  
**Precondición:** El usuario tiene cuenta en el sistema  
**Flujo Principal:**
1. El usuario accede a la página de login
2. Introduce email y contraseña
3. El sistema valida las credenciales
4. El sistema genera un token JWT
5. El usuario es redirigido al Dashboard del Alumno

**Variantes:**
- **V1.2.1:** Credenciales incorrectas → Mostrar mensaje de error, permanecer en login
- **V1.2.2:** Usuario no encontrado → Mostrar mensaje de error genérico (no revelar si el email existe)
- **V1.2.3:** Cuenta bloqueada/inactiva → Mostrar mensaje de contacto con administración
- **V1.2.4:** Token expirado durante la sesión → Redirigir a login automáticamente

### 1.3 Cierre de Sesión
**Actor:** Alumno autenticado  
**Flujo Principal:**
1. El usuario hace clic en "Cerrar Sesión"
2. El sistema elimina el token JWT del cliente
3. El usuario es redirigido a la página de login

---

## 2. Gestión de Cursos

### 2.1 Unirse a un Curso
**Actor:** Alumno autenticado  
**Precondición:** El alumno ha iniciado sesión  
**Flujo Principal:**
1. El alumno accede a la sección "Cursos Disponibles"
2. Introduce el código de inscripción proporcionado por el profesor
3. El sistema valida el código del curso
4. El sistema crea la inscripción en el curso
5. El alumno ve el curso en su lista de cursos

**Variantes:**
- **V2.1.1:** Código de curso inválido → Mostrar mensaje de error, solicitar reintento
- **V2.1.2:** Código de curso expirado → Mostrar mensaje de error, indicar que contacte al profesor
- **V2.1.3:** Alumno ya inscrito → Mostrar mensaje informativo, redirigir al curso
- **V2.1.4:** Curso lleno (límite de alumnos) → Mostrar mensaje de curso completo

### 2.2 Ver Mis Cursos
**Actor:** Alumno autenticado  
**Flujo Principal:**
1. El alumno accede a "Mis Cursos" desde el Dashboard
2. El sistema muestra lista de cursos en los que está inscrito
3. Para cada curso, se muestra: nombre, profesor, número de sesiones, última actividad

### 2.3 Abandonar un Curso
**Actor:** Alumno autenticado  
**Precondición:** El alumno está inscrito en al menos un curso  
**Flujo Principal:**
1. El alumno selecciona un curso
2. El alumno hace clic en "Abandonar Curso"
3. El sistema solicita confirmación
4. El alumno confirma la acción
5. El sistema elimina la inscripción

**Variantes:**
- **V2.3.1:** Alumno cancela la confirmación → Volver a la vista del curso

---

## 3. Práctica de Redacciones (Flujo Principal)

### 3.1 Iniciar Nueva Sesión de Práctica
**Actor:** Alumno autenticado  
**Precondición:** El alumno ha iniciado sesión  
**Flujo Principal:**
1. El alumno hace clic en "Nueva Redacción" o "Comenzar Práctica"
2. El sistema muestra un mensaje de introducción generado por IA
3. El sistema presenta el área de texto para escribir la redacción
4. El alumno escribe su redacción en inglés (máx. 1000 caracteres)

**Variantes:**
- **V3.1.1:** Redacción vacía → Mostrar mensaje indicando mínimo de caracteres
- **V3.1.2:** Redacción muy corta (< 50 caracteres) → Mostrar warning, permitir continuar
- **V3.1.3:** Redacción excede límite → Truncar automáticamente o mostrar contador

### 3.2 Enviar Redacción para Corrección
**Actor:** Alumno autenticado  
**Precondición:** El alumno ha escrito una redacción  
**Flujo Principal:**
1. El alumno hace clic en "Corregir mi Redacción"
2. El sistema muestra estado de carga (loading)
3. El sistema envía la redacción a `/api/correction`
4. La IA analiza la redacción e identifica errores
5. El sistema recibe la corrección con:
   - Texto corregido
   - Lista de errores identificados
   - Evaluación general
6. El sistema muestra la corrección al alumno

**Variantes:**
- **V3.2.1:** Error de conexión con IA → Mostrar mensaje de error, opción de reintentar
- **V3.2.2:** Timeout (> 30 segundos) → Mostrar mensaje de error, ofrecer reintentar
- **V3.2.3:** IA no puede procesar la redacción → Mostrar mensaje de error, sugerir reformular

### 3.3 Ver Detalles de la Corrección
**Actor:** Alumno autenticado  
**Precondición:** Existe una corrección disponible  
**Flujo Principal:**
1. El alumno ve el texto original junto a la corrección
2. El alumno puede hacer clic en "Ver Explicación" para cada error
3. El sistema muestra la explicación detallada del error

### 3.4 Solicitar Ejercicios Personalizados
**Actor:** Alumno autenticado  
**Precondición:** Existe una corrección disponible  
**Flujo Principal:**
1. El alumno hace clic en "Generar Ejercicios"
2. El sistema muestra estado de carga
3. El sistema envía los errores a `/api/exercises`
4. La IA genera ejercicios basados en los errores identificados
5. El sistema recibe y guarda los ejercicios
6. El sistema muestra los ejercicios al alumno

**Variantes:**
- **V3.4.1:** Pocos errores identificados (< 3) → Generar ejercicios genéricos adicionales
- **V3.4.2:** Error de IA → Mostrar mensaje de error, ofrecer continuar sin ejercicios

---

## 4. Resolución de Ejercicios

### 4.1 Resolver Ejercicios (Tipo Rellenar Huecos - fillBlank)
**Actor:** Alumno autenticado  
**Precondición:** Existen ejercicios generados  
**Flujo Principal:**
1. El sistema muestra el primer ejercicio de tipo texto con huecos
2. El alumno completa los huecos con las palabras correctas
3. El alumno hace clic en "Siguiente" o completa el ejercicio
4. El sistema avanza al siguiente ejercicio

**Variantes:**
- **V4.1.1:** Campo vacío → Mostrar mensaje de error, no avanzar
- **V4.1.2:** Alumno abandona ejercicios → Guardar progreso automáticamente

### 4.2 Resolver Ejercicios (Tipo Opción Múltiple - multiple)
**Actor:** Alumno autenticado  
**Precondición:** Existen ejercicios de opción múltiple  
**Flujo Principal:**
1. El sistema muestra el ejercicio con las opciones disponibles
2. El alumno selecciona una de las opciones
3. El alumno hace clic en "Siguiente"
4. El sistema avanza al siguiente ejercicio

### 4.3 Corregir Todos los Ejercicios
**Actor:** Alumno autenticado  
**Precondición:** El alumno ha completado todos los ejercicios  
**Flujo Principal:**
1. El alumno hace clic en "Corregir Ejercicios"
2. El sistema muestra estado de carga
3. El sistema envía las respuestas a `/api/exercise_correction`
4. La IA evalúa cada respuesta
5. El sistema muestra los resultados:
   - Ejercicios correctos (en verde)
   - Ejercicios incorrectos (en rojo) con la respuesta correcta
   - Puntuación total

**Variantes:**
- **V4.3.1:** Todos los ejercicios correctos → Mostrar mensaje de felicitación
- **V4.3.2:** Más del 50% incorrectos → Sugerir generar más ejercicios
- **V4.3.3:** Error de IA → Mostrar mensaje genérico, permitir reintentar

### 4.4 Repetir Ejercicios Fallidos
**Actor:** Alumno autenticado  
**Precondición:** Al menos un ejercicio fue fallado  
**Flujo Principal:**
1. El sistema muestra opción "Repetir Ejercicios Fallidos"
2. El alumno hace clic en la opción
3. El sistema regenera solo los ejercicios fallados
4. El alumno resuelve los ejercicios nuevamente

### 4.5 Generar Más Ejercicios
**Actor:** Alumno autenticado  
**Precondición:** El alumno ha completado los ejercicios actuales  
**Flujo Principal:**
1. El alumno hace clic en "Generar Más Ejercicios"
2. El sistema genera nuevos ejercicios similares
3. El alumno continúa resolviendo

### 4.6 Finalizar Práctica de Ejercicios
**Actor:** Alumno autenticado  
**Precondición:** El alumno ha completado los ejercicios  
**Flujo Principal:**
1. El alumno hace clic en "Finalizar Ejercicios"
2. El sistema guarda el progreso
3. El sistema presenta el área para escribir la redacción mejorada

---

## 5. Evaluación Final

### 5.1 Escribir Redacción Mejorada
**Actor:** Alumno autenticado  
**Precondición:** El alumno ha completado los ejercicios  
**Flujo Principal:**
1. El sistema muestra el área de texto con la redacción original
2. El alumno puede optar por reescribirla o modificarla
3. El alumno escribe su versión mejorada
4. El alumno hace clic en "Enviar para Evaluación"

**Variantes:**
- **V5.1.1:** Alumno no modifica la redacción → Permitir, mostrar warning
- **V5.1.2:** Alumno escribe exactamente igual → Permitir evaluación

### 5.2 Recibir Evaluación Final
**Actor:** Alumno autenticado  
**Precondición:** El alumno ha enviado la redacción mejorada  
**Flujo Principal:**
1. El sistema muestra estado de carga
2. El sistema envía la redacción a `/api/evaluation`
3. La IA compara con la corrección anterior y asigna puntuación (0-10)
4. El sistema muestra:
   - Puntuación final
   - Comparación con la versión original
   - Feedback general
5. El sistema guarda la sesión completa

**Variantes:**
- **V5.2.1:** Mejora significativa (> 2 puntos) → Mostrar mensaje de felicitación
- **V5.2.2:** Sin mejora o empeora → Mostrar mensaje motivacional, sugerir más práctica
- **V5.2.3:** Error de IA → Mostrar mensaje de error, guardar sesión incompleta

---

## 6. Historial y Recuperación de Sesiones

### 6.1 Ver Historial de Sesiones
**Actor:** Alumno autenticado  
**Precondición:** El alumno ha realizado al menos una sesión  
**Flujo Principal:**
1. El alumno accede a "Mi Historial" o "Sesiones Anteriores"
2. El sistema muestra lista de sesiones pasadas:
   - Fecha de la sesión
   - Tema/título de la redacción
   - Puntuación final
   - Duración
3. El alumno puede filtrar por fecha o puntuación

**Variantes:**
- **V6.1.1:** Sin sesiones anteriores → Mostrar mensaje de bienvenida, sugerir comenzar

### 6.2 Ver Detalle de una Sesión Pasada
**Actor:** Alumno autenticado  
**Precondición:** Existe al menos una sesión en el historial  
**Flujo Principal:**
1. El alumno selecciona una sesión del historial
2. El sistema muestra el detalle completo:
   - Redacción original
   - Corrección recibida
   - Ejercicios realizados
   - Respuestas y resultados
   - Redacción final
   - Puntuación

### 6.3 Recuperar una Sesión Incompleta
**Actor:** Alumno autenticado  
**Precondición:** Existe una sesión guardada como incompleta  
**Flujo Principal:**
1. El alumno ve una sesión incompleta en su historial
2. El alumno hace clic en "Continuar"
3. El sistema restaura la sesión desde el último paso completado
4. El alumno continúa desde donde lo dejó

**Variantes:**
- **V6.3.1:** Sesión expirada (> 7 días incompleta) → Mostrar opción de eliminarla
- **V6.3.2:** Alumno elige iniciar nueva sesión → Eliminar sesión incompleta

### 6.4 Eliminar una Sesión
**Actor:** Alumno autenticado  
**Precondición:** Existe al menos una sesión en el historial  
**Flujo Principal:**
1. El alumno selecciona una sesión
2. El alumno hace clic en "Eliminar Sesión"
3. El sistema solicita confirmación
4. El alumno confirma
5. El sistema elimina la sesión y su historial

---

## 7. Casos de Error y Manejo de Excepciones

### 7.1 Pérdida de Conexión Durante la Sesión
**Actor:** Alumno autenticado  
**Precondición:** El alumno está en medio de una sesión  
**Flujo Principal:**
1. Se detecta pérdida de conexión
2. El sistema guarda el estado actual automáticamente
3. El sistema muestra mensaje de "Conexión perdida"
4. Cuando se recupera la conexión, el sistema ofrece continuar
5. El alumno puede continuar o guardar y salir

### 7.2 Token de Sesión Expirado
**Actor:** Alumno autenticado  
**Precondición:** El token JWT ha expirado  
**Flujo Principal:**
1. El sistema detecta token expirado al hacer una petición
2. El sistema redirige a la página de login
3. El sistema muestra mensaje de "Sesión expirada"
4. El usuario debe iniciar sesión nuevamente

### 7.3 Error del Servidor de IA
**Actor:** Alumno autenticado  
**Precondición:** El servicio de IA no responde  
**Flujo Principal:**
1. El sistema detecta error del servicio de IA
2. El sistema muestra mensaje de "Servicio temporalmente no disponible"
3. El sistema ofrece opción de reintentar
4. Si persiste, sugiere contactar al administrador

### 7.4 Navegador Cerrado Durante la Sesión
**Actor:** Alumno autenticado  
**Precondición:** El alumno está en medio de una sesión  
**Flujo Principal:**
1. El navegador se cierra o se pierde el enfoque
2. Al reopenir, el estado se recupera del localStorage/servidor
3. El sistema ofrece restaurar la sesión o comenzar nueva

### 7.5 Límite de Tiempo de Sesión Inactiva
**Actor:** Alumno autenticado  
**Precondición:** El alumno lleva > 30 minutos sin actividad  
**Flujo Principal:**
1. El sistema detecta inactividad prolongada
2. El sistema muestra warning a los 25 minutos
3. Si no hay respuesta, el sistema cierra la sesión
4. La sesión en progreso se guarda como incompleta

---

## 8. Diagrama de Flujo General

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
│      Dashboard del Alumno       │
├───────────────┬─────────────────┤
│               │                 │
▼               ▼                 ▼
┌───────────┐ ┌───────────┐ ┌───────────────┐
│  Cursos   │ │ Nueva     │ │   Historial   │
│ Disponi-  │ │ Sesión    │ │   de Sesiones │
│ bles      │ │           │ │               │
└─────┬─────┘ └─────┬─────┘ └───────┬───────┘
      │            │               │
      │            ▼               │
      │    ┌───────────────┐        │
      │    │ Mensaje de   │        │
      │    │ Introducción │        │
      │    └───────┬───────┘        │
      │            │                │
      │            ▼                │
      │    ┌───────────────┐        │
      │    │ Escribir     │        │
      │    │ Redacción    │        │
      │    └───────┬───────┘        │
      │            │                │
      │            ▼                │
      │    ┌───────────────┐        │
      │    │ Corrección IA │        │
      │    └───────┬───────┘        │
      │            │                │
      │            ▼                │
      │    ┌───────────────┐        │
      │    │ Generar      │        │
      │    │ Ejercicios   │        │
      │    └───────┬───────┘        │
      │            │                │
      │            ▼                │
      │    ┌───────────────┐        │
      │    │ Resolver     │◄───────┤
      │    │ Ejercicios   │        │
      │    └───────┬───────┘        │
      │            │                │
      │    ┌───────┴───────┐        │
      │    ▼               ▼        │
      │ ┌───────────┐ ┌───────────┐ │
      │ │ Corregir  │ │ Generar   │ │
      │ │ Ejercicios│ │ Más       │ │
      │ └─────┬─────┘ └─────┬─────┘ │
      │       │             │        │
      │       └──────┬──────┘        │
      │              │                │
      │              ▼                │
      │    ┌───────────────┐        │
      │    │ Reescribir   │        │
      │    │ Redacción    │        │
      │    └───────┬───────┘        │
      │            │                │
      │            ▼                │
      │    ┌───────────────┐        │
      │    │ Evaluación   │        │
      │    │ Final (0-10) │        │
      │    └───────┬───────┘        │
      │            │                │
      │            ▼                │
      │    ┌───────────────┐        │
      │    │ Sesión        │        │
      │    │ Completada    │        │
      │    └───────────────┘        │
      │                              │
      └──────────────────────────────┘
```

---

## 9. Resumen de Endpoints de API Utilizados

| Acción | Endpoint | Método | Auth |
|--------|----------|--------|------|
| Registro | `/api/auth/register` | POST | No |
| Login | `/api/auth/login` | POST | No |
| Mi perfil | `/api/auth/me` | GET | Sí |
| Cursos disponibles | `/api/courses/available` | GET | Sí |
| Inscribirse en curso | `/api/courses/enroll` | POST | Sí |
| Ver mis cursos | `/api/courses` | GET | Sí |
| Ver detalle curso | `/api/courses/{id}` | GET | Sí |
| Obtener introducción | `/api/introduction` | POST | No* |
| Corregir redacción | `/api/correction` | POST | No* |
| Generar ejercicios | `/api/exercises` | POST | No* |
| Corregir ejercicios | `/api/exercise_correction` | POST | No* |
| Evaluar redacción final | `/api/evaluation` | POST | No* |
| Ver sesiones | `/api/sessions` | GET | Sí |
| Guardar sesión ejercicios | `/api/exercises/session` | POST | Sí |
| Ver sesión específica | `/api/exercises/session/{id}` | GET | Sí |
| Actualizar sesión | `/api/exercises/session/{id}` | PUT | Sí |

*Los endpoints de IA (`/api/correction`, `/api/exercises`, etc.) pueden funcionar sin auth en el flujo principal de práctica libre (HomeController).

---

*Documento generado para el proyecto teacher.ai - Caso de Uso del Alumno*

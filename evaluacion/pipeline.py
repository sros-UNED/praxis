"""
Adaptador al backend existente. No modifica ni una linea del codigo de TeacherAI:
lo importa y lo invoca.

Como se invoca el pipeline
--------------------------
Se levanta la aplicacion Flask de `backend/hello.py` en el propio proceso y se
usa su cliente de pruebas para hacer POST a los endpoints reales
(/api/correction, /api/exercises, /api/exercise_correction, /api/evaluation).

Ventaja sobre llamar a los servicios por separado: se ejercita exactamente el
mismo camino de codigo que usa el frontend -- incluido el `STRICT_JSON_ORDER`
que `hello.py` anade al prompt del usuario y el ensamblado de prompts de
`prompt_service` -- sin arrancar un servidor y sin tocar el navegador.

Aislamiento
-----------
- `DATABASE_URL` se apunta a una base de datos de trabajo dentro del modulo
  antes de importar el backend, para no escribir en `backend/instance/teacher_ai.db`.
- En modo --dry-run se sustituye SOLO la llamada de red al proveedor del modelo
  (`models.chat_gpt_api.run`). Todo lo demas -- rutas, prompts, parseo -- se
  ejecuta de verdad.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

DIR_MODULO = Path(__file__).resolve().parent
DIR_REPO = DIR_MODULO.parent
DIR_BACKEND = DIR_REPO / "backend"

# Nombre de modelo -> valor del enum Models del backend (services/model_service.py)
MODELOS = {"chat_gpt": 1, "llama2": 2, "llama3": 3, "together": 4}

ETAPAS = ["correccion", "ejercicios", "correccion_ejercicios", "evaluacion"]


@dataclass
class Respuesta:
    """Resultado de una llamada a una etapa del pipeline."""

    etapa: str
    ok: bool
    segundos: float
    crudo: str | None = None
    datos: dict | list | None = None
    estado_json: str = "no_aplica"   # valido | recuperado | invalido | no_aplica
    error: str | None = None
    caracteres_entrada: int = 0
    caracteres_salida: int = 0

    def resumen(self) -> dict:
        return {
            "etapa": self.etapa,
            "ok": self.ok,
            "segundos": round(self.segundos, 3),
            "estado_json": self.estado_json,
            "error": self.error,
            "caracteres_entrada": self.caracteres_entrada,
            "caracteres_salida": self.caracteres_salida,
            "tokens_aprox": round((self.caracteres_entrada + self.caracteres_salida) / 4),
        }


# --------------------------------------------------------------------------
# Parseo tolerante de la salida del modelo
# --------------------------------------------------------------------------

_VALLA = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.S)


def parsear_json(crudo: str) -> tuple[object | None, str]:
    """
    Intenta interpretar la salida del modelo como JSON.

    Devuelve (objeto, estado) con estado:
      valido     -- json.loads directo sobre la cadena tal cual llego
      recuperado -- hubo que limpiar vallas markdown o recortar hasta las llaves
      invalido   -- no se pudo interpretar

    La distincion importa: 'valido' es la tasa que mide si el contrato JSON del
    prompt se respeta de verdad, y 'recuperado' mide cuanto trabajo de rescate
    hace falta en produccion.
    """
    if crudo is None:
        return None, "invalido"
    try:
        return json.loads(crudo), "valido"
    except (ValueError, TypeError):
        pass

    candidatos = []
    m = _VALLA.search(crudo)
    if m:
        candidatos.append(m.group(1))
    for apertura, cierre in (("{", "}"), ("[", "]")):
        i, j = crudo.find(apertura), crudo.rfind(cierre)
        if i != -1 and j > i:
            candidatos.append(crudo[i : j + 1])
    for cand in candidatos:
        try:
            return json.loads(cand), "recuperado"
        except (ValueError, TypeError):
            continue
    return None, "invalido"


# --------------------------------------------------------------------------
# Sustituto del modelo para --dry-run
# --------------------------------------------------------------------------

class _ContextoSimulado:
    """Guarda la redaccion en curso para que el sustituto pueda simular."""

    redaccion = None
    tasa_deteccion = 0.7   # fraccion de errores de oro que el simulador 'detecta'
    tasa_espuria = 0.2     # errores inventados, sobre los detectados


CTX = _ContextoSimulado()


class _RespuestaSimulada:
    """Imita models.ollama_api.Answer (atributos .answer y .elapse)."""

    def __init__(self, answer: str, elapse: float = 0.0):
        self.answer = answer
        self.elapse = elapse


def _simular(user_prompt: str, sys_prompt: str) -> _RespuestaSimulada:
    """
    Genera una respuesta sintetica coherente con el esquema de cada prompt.

    Identifica la etapa por el contenido del prompt de sistema, que es el
    contenido real de backend/prompts/*.txt.
    """
    sp = (sys_prompt or "").lower()
    red = CTX.redaccion

    if "identify errors on text" in sp or "identify inaccuracies" in sp:
        errores = []
        if red is not None:
            n = int(len(red.ediciones) * CTX.tasa_deteccion)
            for ed in red.ediciones[:n]:
                errores.append(
                    {
                        "error": red.texto[ed.ini : ed.fin] or "(insercion)",
                        "type": "grammatical",
                        "correction": ed.correccion,
                        "description": "SIMULADO",
                    }
                )
            for k in range(int(n * CTX.tasa_espuria)):
                errores.append(
                    {
                        "error": f"__espurio_{k}__",
                        "type": "orthographic",
                        "correction": "x",
                        "description": "SIMULADO espurio",
                    }
                )
        cuenta = {"grammatical": 0, "orthographic": 0, "connectors": 0}
        for e in errores:
            cuenta[e["type"]] = cuenta.get(e["type"], 0) + 1
        payload = {
            "corrected_text": red.texto_corregido() if red is not None else "",
            "first_evaluation": "SIMULADO",
            "answer": "SIMULADO",
            "evaluation": "SIMULADO",
            "level": "B2",
            "level_explanation": "SIMULADO",
            "errors_count": cuenta,
            "errors": errores,
        }
    elif "targeted english exercises" in sp or "create 3 targeted" in sp:
        tareas = []
        base = []
        if red is not None:
            base = [(red.texto[e.ini : e.fin], e.correccion) for e in red.ediciones[:3]]
        for i, (mal, bien) in enumerate(base or [("in", "on")]):
            tareas.append(
                {
                    "instructions": "SIMULADO: corrige la frase",
                    "skill": "grammar",
                    "type": "fillBlank",
                    "exercises": [
                        {
                            "exercise": f"SIMULADO ___ ({mal})",
                            "solution": bien,
                            "hint": "SIMULADO",
                        }
                    ],
                }
            )
        payload = {"tasks": tareas}
    elif "definitive_correction" in sp or "correct next exercises" in sp:
        try:
            entrada = json.loads(user_prompt[: user_prompt.rfind("]") + 1])
        except Exception:
            entrada = []
        correcciones = []
        n_ok = 0
        for item in entrada if isinstance(entrada, list) else []:
            igual = str(item.get("student_answer", "")).strip().lower() == str(
                item.get("correct_answer", "")
            ).strip().lower()
            n_ok += int(igual)
            correcciones.append(
                {
                    "definitive_correction": "correct" if igual else "incorrect",
                    "correction": "SIMULADO",
                    "feedback": "SIMULADO",
                }
            )
        total = max(len(correcciones), 1)
        pct = round(100 * n_ok / total)
        payload = {
            "corrections": correcciones,
            "feedback_summary": "SIMULADO",
            "correction_summary": "SIMULADO",
            "evaluation": "SIMULADO",
            "correct_answers": pct,
            "continue_practice": pct < 75,
        }
    elif "assign a score from 0 to 10" in sp or "evaluate the student new redaction" in sp:
        nota = 5.0
        if red is not None and red.nota_redaccion is not None:
            # Se ancla en la nota del examinador con un sesgo fijo, para que la
            # correlacion simulada no sea ni perfecta ni nula.
            nota = min(10.0, round(red.nota_redaccion * 1.7 + 0.5, 1))
        payload = {
            "correction_summary": "SIMULADO",
            "evaluation": "SIMULADO",
            "score": nota,
        }
    else:
        payload = {"SIMULADO": True}

    return _RespuestaSimulada(json.dumps(payload, ensure_ascii=False), 0.0)


# --------------------------------------------------------------------------
# Pipeline
# --------------------------------------------------------------------------

class Pipeline:
    """
    Envoltura sobre la app Flask de TeacherAI.

    Uso:
        p = Pipeline(modelo="chat_gpt", dry_run=False)
        r = p.correccion(texto)
    """

    def __init__(self, modelo: str = "chat_gpt", dry_run: bool = False,
                 tasa_deteccion: float = 0.7, tasa_espuria: float = 0.2):
        if modelo not in MODELOS:
            raise ValueError(f"modelo no reconocido: {modelo}. Opciones: {list(MODELOS)}")
        self.modelo = modelo
        self.dry_run = dry_run
        CTX.tasa_deteccion = tasa_deteccion
        CTX.tasa_espuria = tasa_espuria

        # Aislar la base de datos ANTES de importar el backend.
        trabajo = DIR_MODULO / ".cache"
        trabajo.mkdir(exist_ok=True)
        os.environ.setdefault("DATABASE_URL", f"sqlite:///{trabajo / 'evaluacion.db'}")
        os.environ.setdefault("JWT_SECRET_KEY", "clave-solo-para-evaluacion-local")

        # hello.py llama a load_dotenv() sin ruta, que busca desde el directorio
        # de trabajo hacia arriba: si se lanza esto desde otro sitio, no
        # encuentra el .env del repositorio. Se cargan aqui explicitamente, sin
        # sobreescribir lo que ya venga exportado en el entorno.
        self._env_cargados = []
        for ruta_env in (DIR_REPO / ".env", DIR_BACKEND / ".env"):
            try:
                if not ruta_env.exists():
                    continue
                from dotenv import load_dotenv
                load_dotenv(ruta_env, override=False)
                self._env_cargados.append(str(ruta_env))
            except (OSError, ImportError) as exc:
                # Entornos con permisos restringidos pueden impedir hasta el
                # stat del fichero; no es motivo para abortar.
                self._env_cargados.append(f"{ruta_env} (no leido: {type(exc).__name__})")

        # backend/hello.py hace `os.environ["OPENAI_API_KEY"] = os.getenv(...)`
        # al importarse, lo que revienta con TypeError si la variable no existe.
        # En modo simulado se pone un relleno (no se llama a ningun proveedor);
        # en modo real se exige la credencial de verdad y se avisa con claridad.
        clave = os.environ.get("OPENAI_API_KEY")
        if dry_run:
            if not clave:
                os.environ["OPENAI_API_KEY"] = "sin-clave-modo-dry-run"
        elif not clave and modelo == "chat_gpt":
            raise RuntimeError(
                "No hay OPENAI_API_KEY en el entorno y el modelo elegido la "
                "necesita.\n"
                "  - Para una prueba sin coste:  python evaluacion.py --dry-run\n"
                "  - Para una evaluacion real:   export OPENAI_API_KEY=...  "
                "(o definela en el .env del repositorio)"
            )
        elif not clave:
            # Modelos locales o de otro proveedor: hello.py aun exige la variable.
            os.environ["OPENAI_API_KEY"] = "no-aplica-a-este-modelo"

        if str(DIR_BACKEND) not in sys.path:
            sys.path.insert(0, str(DIR_BACKEND))

        import hello  # noqa: E402  (la app Flask real de TeacherAI)
        from services import analysis_service  # noqa: E402

        self._hello = hello
        self._cliente = hello.app.test_client()
        analysis_service.setModel(MODELOS[modelo])

        if dry_run:
            import models.chat_gpt_api as api_gpt  # noqa: E402
            api_gpt.run = _simular
            self._nota_modelo = "SIMULADO (--dry-run): no se ha llamado a ningun proveedor"
        else:
            self._nota_modelo = f"real: {modelo}"

    # ---- utilidades internas -------------------------------------------

    def _post(self, etapa: str, ruta: str, cuerpo: dict) -> Respuesta:
        entrada = json.dumps(cuerpo, ensure_ascii=False)
        t0 = time.perf_counter()
        try:
            resp = self._cliente.post(ruta, json=cuerpo)
            seg = time.perf_counter() - t0
            if resp.status_code != 200:
                return Respuesta(etapa, False, seg, error=f"HTTP {resp.status_code}",
                                 caracteres_entrada=len(entrada))
            crudo = (resp.get_json() or {}).get("answer")
            datos, estado = parsear_json(crudo)
            return Respuesta(
                etapa=etapa,
                ok=datos is not None,
                segundos=seg,
                crudo=crudo,
                datos=datos,
                estado_json=estado,
                error=None if datos is not None else "salida no interpretable como JSON",
                caracteres_entrada=len(entrada),
                caracteres_salida=len(crudo or ""),
            )
        except Exception as exc:  # fallo de red, credencial ausente, etc.
            return Respuesta(etapa, False, time.perf_counter() - t0,
                             error=f"{type(exc).__name__}: {exc}",
                             caracteres_entrada=len(entrada))

    # ---- etapas del bucle ----------------------------------------------

    def correccion(self, texto: str) -> Respuesta:
        """Etapa 3 del bucle: corregir la redaccion del alumno."""
        return self._post("correccion", "/api/correction",
                          {"user_prompt": texto, "sys_prompt": ""})

    def ejercicios(self, texto: str, texto_corregido: str,
                   conteo_errores: dict) -> Respuesta:
        """Etapa 4: generar ejercicios dirigidos a los errores detectados."""
        return self._post("ejercicios", "/api/exercises",
                          {"original_text": texto,
                           "corrected_text": texto_corregido,
                           "errors_count": conteo_errores})

    def correccion_ejercicios(self, items: list[dict]) -> Respuesta:
        """
        Etapa 5: corregir las respuestas a los ejercicios.

        `items` es una lista de {orginal_statment, student_answer, correct_answer}
        (el nombre de campo con errata es el que espera el prompt del backend).
        """
        return self._post("correccion_ejercicios", "/api/exercise_correction",
                          {"user_prompt": json.dumps(items, ensure_ascii=False),
                           "sys_prompt": ""})

    def evaluacion(self, evaluacion_previa: str, redaccion_nueva: str,
                   resumenes_ejercicios: list[str]) -> Respuesta:
        """Etapa 6: evaluacion final con nota de 0 a 10."""
        cuerpo = {
            "previous_evaluation": evaluacion_previa,
            "redaction": redaccion_nueva,
            "exercises_evaluation": resumenes_ejercicios,
        }
        return self._post("evaluacion", "/api/evaluation",
                          {"user_prompt": json.dumps(cuerpo, ensure_ascii=False),
                           "sys_prompt": ""})

    # ---- metadatos ------------------------------------------------------

    def info(self) -> dict:
        """Datos del entorno que deben quedar registrados en el informe."""
        info = {
            "modelo_solicitado": self.modelo,
            "modo": "dry-run" if self.dry_run else "real",
            "nota": self._nota_modelo,
            "base_de_datos": os.environ.get("DATABASE_URL"),
            "ficheros_env": self._env_cargados,
        }
        try:
            import models.chat_gpt_api as api_gpt
            info["modelo_backend"] = getattr(api_gpt, "model", None)
            fuente = sys.modules["models.chat_gpt_api"].__file__
            with open(fuente, encoding="utf-8") as fh:
                m = re.search(r"temperature\s*=\s*([0-9.]+)", fh.read())
            info["temperatura_backend"] = float(m.group(1)) if m else None
        except Exception:
            pass
        return info

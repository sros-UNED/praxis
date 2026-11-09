"""
Los números del dashboard que el profesor ve de cada alumno.

Qué resuelve
------------
El informe anterior giraba entero alrededor de los errores por 100 palabras.
Ese indicador tiene tres problemas: mezcla clases de error que el sistema
detecta de forma muy desigual, depende de la consigna, y —el peor— se puede
bajar escribiendo más corto y más fácil. Un alumno que deja de arriesgar baja su
tasa de error sin haber aprendido nada.

Aquí el eje pasa a ser la CLASE de error, y la tasa queda como contexto, dibujada
siempre junto a las palabras escritas para que se vea si el texto encoge.

Cinco bloques, que son los cinco paneles:

  actividad   lo que ha hecho, sin interpretar
  mejora      en qué falla y si está cambiando (primeras redacciones vs últimas)
  reparto     lo que falla frente a lo que el sistema le pone a practicar
  evolucion   la tasa de error y la longitud de cada redacción
  grupo       dónde está dentro de su clase y en qué se diferencia de ella

Nada de esto se guarda: se calcula de `essays`, `detected_errors` y
`session_exercises`, que es donde están los números de cada alumno. Guardar
además los agregados sería duplicar un dato que puede quedar desfasado.
"""

from __future__ import annotations

import logging
from statistics import median

from sqlalchemy.orm import Session

from models.database import Course, CourseEnrollment, ExerciseSession, User
from services.analytics_service import _student_bundle, pseudonym
from services.matriculas import matriculas_de_alumnos
from teaching.clases import CLASES

logger = logging.getLogger(__name__)

# Nombre de cada clase para el profesor. El codigo interno es en una palabra;
# esto es lo que se lee en el informe.
NOMBRE_CLASE = {
    "equivocada": "palabra equivocada",
    "flexion": "forma equivocada",
    "falta": "falta una palabra",
    "ortografia": "ortografía",
    "sobra": "palabra sobrante",
    "orden": "orden",
}

# Minimo de alumnos para que la comparacion con el grupo signifique algo. Es el
# valor por defecto: el profesor puede cambiarlo, porque solo el sabe si su
# clase de doce es comparable o si son tres grupos distintos juntos.
MIN_ALUMNOS_GRUPO = 10
MIN_TEXTOS_PARA_COMPARAR = 3


def _originales(textos: list) -> list:
    """Textos originales ordenados por fecha. Las reescrituras no cuentan."""
    return sorted([t for t in textos if not t.get("is_rewrite")],
                  key=lambda t: (t.get("submitted_at") or "", t["text_id"]))


def _con_desglose(textos: list) -> list:
    """
    Los textos de los que consta la lista de errores, uno a uno y con su clase.

    Hace falta para todo lo que se cuenta POR CLASE. Una redacción de la que
    solo se guardó el total —o de la que no se guardó nada— aporta sus palabras
    al denominador y ningún error al numerador, así que la tasa por clase baja
    sola y el alumno parece mejorar por una redacción que no se registró. El
    informe entero descansa en que nulo no es cero; aquí también.

    `metric_source` lo pone analytics_service: "tables" es la lista completa,
    "errors_count" solo el total que dio el modelo y "tables_no_errors" ni una
    cosa ni la otra.
    """
    return [t for t in textos if t.get("metric_source") == "tables"]


def _errores_por_clase(errores: list, ids_texto=None) -> dict:
    cuenta = {c: 0 for c in CLASES}
    for e in errores:
        if ids_texto is not None and e.get("text_id") not in ids_texto:
            continue
        clase = e.get("error_class")
        if clase in cuenta:
            cuenta[clase] += 1
    return cuenta


def _tasa(n: int, palabras: int):
    return round(n / palabras * 100, 2) if palabras else None


def _mejora(textos: list, errores: list) -> dict:
    """
    Perfil por clase en las primeras redacciones frente a las últimas.

    Se parte por la MITAD y no por un número fijo de textos: con cuatro
    redacciones un corte de dos y dos deja fuera el medio, y con diez sobra
    información. Y se agrupa en vez de mirarlas una a una porque los recuentos
    por clase son pequeños: un alumno puede tener dos faltas de ortografía en un
    texto y ninguna en el siguiente por el azar del tema que le tocó.
    """
    todas = _originales(textos)
    orig = _con_desglose(todas)
    sin_desglose = len(todas) - len(orig)
    if len(orig) < 2:
        verbo = "tiene" if len(orig) == 1 else "tienen"
        motivo = ("hacen falta al menos dos redacciones para comparar"
                  if not sin_desglose else
                  f"de sus {len(todas)} redacciones solo {len(orig)} {verbo} los errores "
                  f"registrados uno a uno, y hacen falta dos para comparar")
        return {"disponible": False, "motivo": motivo, "clases": [],
                "n_primeras": len(orig), "n_ultimas": 0,
                "n_sin_desglose": sin_desglose}

    mitad = len(orig) // 2
    primeras, ultimas = orig[:mitad], orig[mitad:]
    pal_p = sum(t["word_count"] or 0 for t in primeras)
    pal_u = sum(t["word_count"] or 0 for t in ultimas)
    cnt_p = _errores_por_clase(errores, {t["text_id"] for t in primeras})
    cnt_u = _errores_por_clase(errores, {t["text_id"] for t in ultimas})

    clases = [{
        "clase": c,
        "nombre": NOMBRE_CLASE.get(c, c),
        "primeras_n": cnt_p[c], "primeras_tasa": _tasa(cnt_p[c], pal_p),
        "ultimas_n": cnt_u[c], "ultimas_tasa": _tasa(cnt_u[c], pal_u),
    } for c in CLASES]
    # De más a menos errores en total: lo que más falla, arriba.
    clases.sort(key=lambda d: -(d["primeras_n"] + d["ultimas_n"]))
    return {"disponible": True, "motivo": None, "clases": clases,
            "n_primeras": len(primeras), "n_ultimas": len(ultimas),
            "palabras_primeras": pal_p, "palabras_ultimas": pal_u,
            # Cuántas quedan fuera por no tener los errores uno a uno. Se
            # declara en vez de callarlo: si son la mitad, el panel vale poco.
            "n_sin_desglose": sin_desglose}


def _reparto(errores: list, respuestas: list) -> dict:
    """
    Dos repartos: el de sus errores y el de los ejercicios que ha recibido.

    Van en porcentaje porque son unidades distintas —errores y preguntas— y lo
    único comparable entre ellas es cómo se distribuyen. Si el sistema acierta,
    las dos distribuciones se parecen.

    De los ejercicios de rellenar huecos no se deduce qué clase practican, así
    que se declara sobre cuántos se ha podido calcular: fingir que están todos
    daría un reparto falso.
    """
    err = _errores_por_clase(errores)
    ej = {c: 0 for c in CLASES}
    con_clase = 0
    for a in respuestas:
        clase = a.get("target_class")
        if clase in ej:
            ej[clase] += 1
            con_clase += 1
    tot_e = sum(err.values()) or 1
    tot_j = sum(ej.values()) or 1
    clases = [{
        "clase": c, "nombre": NOMBRE_CLASE.get(c, c),
        "errores": err[c], "errores_pct": round(err[c] / tot_e * 100, 1),
        "ejercicios": ej[c], "ejercicios_pct": round(ej[c] / tot_j * 100, 1),
    } for c in CLASES]
    clases.sort(key=lambda d: -d["errores"])
    return {"clases": clases, "errores_total": sum(err.values()),
            "ejercicios_con_clase": con_clase, "ejercicios_total": len(respuestas)}


def _evolucion(textos: list) -> list:
    """La tasa de error y la longitud de cada redacción, en orden."""
    return [{"orden": i, "fecha": t.get("submitted_at"),
             "e100": t.get("e100"), "palabras": t.get("word_count"),
             "errores": t.get("error_count")}
            for i, t in enumerate(_originales(textos), start=1)]


def _e100_reciente(textos: list, errores: list):
    """Tasa de error de la segunda mitad: cómo escribe AHORA, no de media."""
    orig = [t for t in _originales(textos) if t.get("e100") is not None]
    if not orig:
        return None, {}
    mitad = len(orig) // 2 if len(orig) > 1 else 0
    ultimas = orig[mitad:]
    palabras = sum(t["word_count"] or 0 for t in ultimas)
    n = sum(t["error_count"] or 0 for t in ultimas)

    # El total puede salir de un recuento sin desglosar, pero el reparto por
    # clase no: ahí solo cuentan las redacciones con la lista error a error, y
    # con sus palabras. Si no, las clases se diluyen contra un denominador que
    # incluye textos que no han aportado ningún error.
    con = _con_desglose(ultimas)
    pal_con = sum(t["word_count"] or 0 for t in con)
    cuenta = _errores_por_clase(errores, {t["text_id"] for t in con})
    porclase = {c: _tasa(v, pal_con) for c, v in cuenta.items()}
    return _tasa(n, palabras), porclase


def _grupo(db: Session, alumno_id: int, curso, min_alumnos: int) -> dict:
    """
    Dónde está el alumno dentro de su clase, y en qué se diferencia.

    Se compara contra SU CLASE y no contra todos los alumnos del mismo nivel:
    es el grupo que ha escrito sobre las mismas consignas, y una carta de
    reclamación y una narración no producen los mismos errores por 100 palabras.

    Por debajo del mínimo de alumnos no se devuelve nada: con seis compañeros la
    mediana no significa gran cosa y las diferencias por clase serían ruido.
    """
    vacio = {"disponible": False, "n_alumnos": 0, "min_alumnos": min_alumnos}
    if curso is None:
        return dict(vacio, motivo="el alumno no está en ningún curso")

    # Solo alumnos: un profesor matriculado en su propio curso para probar la
    # herramienta no puede entrar en la nube de puntos ni mover la mediana.
    matriculas = matriculas_de_alumnos(db, curso.id)
    e100s, perfiles, mio, mi_perfil = [], [], None, {}
    for m in matriculas:
        est = db.query(User).filter(User.id == m.student_id).first()
        if not est:
            continue
        sesiones = db.query(ExerciseSession).filter(
            ExerciseSession.user_id == est.id,
            (ExerciseSession.course_id == curso.id) | (ExerciseSession.course_id.is_(None)),
        ).all()
        b = _student_bundle(db, est, sesiones, curso.id)
        if len(_originales(b["texts"])) < MIN_TEXTOS_PARA_COMPARAR:
            continue
        e100, porclase = _e100_reciente(b["texts"], b["errors"])
        if e100 is None:
            continue
        e100s.append(e100)
        perfiles.append(porclase)
        if est.id == alumno_id:
            mio, mi_perfil = e100, porclase

    n = len(e100s)
    if n < min_alumnos:
        return dict(vacio, n_alumnos=n, motivo=(
            f"solo {n} alumnos del grupo tienen {MIN_TEXTOS_PARA_COMPARAR} "
            f"redacciones o más; hacen falta {min_alumnos} para comparar"))

    ordenados = sorted(e100s)
    def pct(p):
        k = (len(ordenados) - 1) * p
        lo, hi = int(k), min(int(k) + 1, len(ordenados) - 1)
        return round(ordenados[lo] + (ordenados[hi] - ordenados[lo]) * (k - lo), 2)

    por_clase = []
    for c in CLASES:
        valores = [p.get(c) for p in perfiles if p.get(c) is not None]
        if not valores:
            continue
        med = round(median(valores), 2)
        yo = mi_perfil.get(c)
        por_clase.append({
            "clase": c, "nombre": NOMBRE_CLASE.get(c, c),
            "alumno": yo, "mediana_grupo": med,
            "diferencia": None if yo is None else round(yo - med, 2),
        })
    por_clase.sort(key=lambda d: -(d["diferencia"] or 0))

    return {
        "disponible": mio is not None, "motivo": None if mio is not None else
            "este alumno aún no tiene redacciones suficientes para situarlo",
        "n_alumnos": n, "min_alumnos": min_alumnos,
        "e100_alumno": mio, "e100_grupo": ordenados,
        "mediana": round(median(ordenados), 2), "q1": pct(0.25), "q3": pct(0.75),
        "por_clase": por_clase,
    }


def dashboard_alumno(db: Session, student_id: int, teacher_id: int,
                     min_alumnos: int = MIN_ALUMNOS_GRUPO, course_id=None):
    """Los cinco paneles del informe de un alumno. -> (dict, error)"""
    alumno = db.query(User).filter(User.id == student_id).first()
    if not alumno:
        return None, "Alumno no encontrado"

    # Solo sus cursos: un profesor no ve el informe de un alumno que no es suyo.
    mios = {c.id: c for c in db.query(Course).filter(Course.teacher_id == teacher_id).all()}
    suyos = {m.course_id for m in db.query(CourseEnrollment).filter(
        CourseEnrollment.student_id == student_id).all()}
    comunes = [mios[cid] for cid in suyos if cid in mios]
    if not comunes:
        return None, "No tienes permiso para ver este alumno"
    curso = next((c for c in comunes if c.id == course_id), comunes[0])

    sesiones = db.query(ExerciseSession).filter(
        ExerciseSession.user_id == student_id,
        (ExerciseSession.course_id == curso.id) | (ExerciseSession.course_id.is_(None)),
    ).all()
    b = _student_bundle(db, alumno, sesiones, curso.id)

    return {
        "alumno": {"id": alumno.id, "nombre": alumno.name or alumno.username,
                   "codigo": pseudonym(alumno.id), "nivel": _nivel(b["texts"])},
        "curso": {"id": curso.id, "nombre": curso.name},
        "actividad": b["dose"],
        "mejora": _mejora(b["texts"], b["errors"]),
        "reparto": _reparto(b["errors"], b["answers"]),
        "evolucion": _evolucion(b["texts"]),
        "grupo": _grupo(db, student_id, curso, min_alumnos),
    }, None


def _nivel(textos: list) -> dict:
    orig = [t for t in _originales(textos) if t.get("level")]
    if not orig:
        return {"primero": None, "ultimo": None}
    return {"primero": orig[0]["level"], "ultimo": orig[-1]["level"]}

#!/usr/bin/env python
"""
Siembra un curso de demostración para poder mirar el informe del profesor.

No llama al modelo: escribe directamente en las tablas lo que la corrección
habría dejado. Sirve para comprobar que la pantalla se ve bien, NO para medir
nada: los textos y los errores son inventados.

    ../teacher/bin/python scripts/sembrar_demo.py            siembra
    ../teacher/bin/python scripts/sembrar_demo.py --limpiar  lo deshace

Todo lo que crea queda marcado: los alumnos tienen el correo acabado en
@demo.local y el curso se llama como MARCA_CURSO. --limpiar borra eso y solo
eso, así que los datos de verdad no se tocan. Antes de escribir deja una copia
de la base al lado, con la fecha en el nombre.
"""
import argparse
import json
import os
import random
import re
import shutil
import sys
from datetime import datetime, timedelta

import bcrypt

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.database import (  # noqa: E402
    SessionLocal, engine, User, Course, CourseEnrollment,
    ExerciseSession, Essay, DetectedError, SessionExercise)
from teaching.clases import (  # noqa: E402
    CLASES, FALTA, SOBRA, ORTOGRAFIA, FLEXION, ORDEN, EQUIVOCADA,
    clase_de_error, reparto_de_ejercicios)


def hash_password(password: str) -> str:
    """
    El mismo bcrypt que usa auth_service.

    No se importa de allí a propósito: ese módulo exige JWT_SECRET_KEY nada más
    cargarse, y para sembrar una base no hace falta firmar ningún token.
    """
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


MARCA_CORREO = "@demo.local"
MARCA_CURSO = "3º ESO B (demostración)"
CLAVE = "12345678"   # la misma que la del profesor: una sola que recordar

# La categoría que declara el sistema, que son tres, frente a la clase
# lingüística, que son seis. Las dos se guardan y las dos se usan: el informe
# va por clase, pero `system_type` es lo que devuelve el modelo.
CATEGORIA = {
    ORTOGRAFIA: "orthographic",
    FLEXION: "grammatical",
    EQUIVOCADA: "grammatical",
    FALTA: "grammatical",
    SOBRA: "grammatical",
    ORDEN: "grammatical",
}

CONSIGNAS = [
    "Write an email to a friend describing your last holiday.",
    "Write a short article about the advantages of living in a big city.",
    "Write a letter of complaint about a product you bought online.",
    "Describe a person who has influenced you and explain why.",
    "Write a story that begins: 'When I opened the door, I knew something was wrong.'",
]

TEXTOS = [
    """Last summer I went to Galicia with my family. We stayed in a small
    village near the coast and the weather was not very good, but we enjoyed it
    a lot. Every morning we walked to the beach and my brother tried to surf,
    although he fell into the water many times. In the afternoon we visited the
    old town and ate seafood in a restaurant that my father found on the
    internet. The people there were very friendly and they explained us the
    history of the place. I think it was one of the best holidays of my life
    because we spent a lot of time together and we did not look at our phones.
    Next year I want to return to the same village with my cousins.""",

    """In my opinion living in a big city has many advantages. First of all,
    there are more opportunities to find a job and the salaries are usually
    higher than in a small town. Moreover, you can go to the cinema, to concerts
    and to museums whenever you want, and public transport allows you to move
    without a car. However, the life in a city is also stressful and expensive,
    and sometimes people feel alone even if they are surrounded by thousands of
    persons. In conclusion, I believe that the advantages are more important
    than the disadvantages, specially for young people who are starting their
    professional career.""",

    """I am writing to complain about a pair of headphones that I bought in your
    online shop on the third of March. When the package arrived, the box was
    damaged and one of the headphones did not work. I tried to contact with your
    customer service three times but nobody answered my emails. I have been a
    client of your company since two years and this is the first time that I
    have a problem like this. I would like to receive a refund or a new product
    as soon as possible. I look forward to hearing from you soon.""",

    """The person who has influenced me the most is my grandmother. She was born
    in a little village in Extremadura and she could not go to the university
    because her family was poor, but she always read a lot of books. When I was
    a child she told me stories every night and she teached me that education is
    the most important thing in the life. Now she is eighty years old and she
    still goes to the library every week. I admire her because she never
    complains and she always finds a reason to laugh.""",

    """When I opened the door, I knew something was wrong. The lights were off
    and there was a strange noise coming from the kitchen. I walked slowly and I
    tried to not make noise. On the table there was a letter with my name
    writed on it. My hands were shaking when I opened the envelope. Inside there
    was only a photograph of my family in the beach, but somebody had drawn a
    red circle around my father. I ran to the street and I called the police,
    and then I remembered that my brother loves this kind of jokes.""",

    """Technology has changed the way we study. Nowadays students can find
    information in a few seconds and they can watch videos that explain
    difficult concepts. In the past, if you did not understand something in
    class, you had to wait until the next day to ask the teacher. On the other
    hand, many students are distracted by social networks and they cannot
    concentrate during a long time. I think that the solution is not to prohibit
    the phones but to learn how to use them in a responsible way.""",
]


def _limpio(t):
    return re.sub(r"\s+", " ", t).strip()


def _palabras(t):
    """Palabras del texto con su posición, para colgar de ellas los errores."""
    return [(m.group(), m.start(), m.end()) for m in re.finditer(r"[A-Za-z']+", t)]


# Correcciones plausibles por clase. No hay que creérselas: lo que importa es
# que el fragmento esté de verdad en el texto y que la clase sea coherente.
CAMBIOS = {
    ORTOGRAFIA: lambda p: (p, p[:-1] + "e" if len(p) > 4 else p + "e"),
    FLEXION: lambda p: (p, p + "ed" if not p.endswith("ed") else p[:-2]),
    EQUIVOCADA: lambda p: (p, "which" if p.lower() != "which" else "that"),
    SOBRA: lambda p: (p, ""),
    ORDEN: lambda p: (p, p.upper()),
    FALTA: lambda p: (p, "the " + p),
}

DESCRIPCION = {
    ORTOGRAFIA: "Revisa cómo se escribe esta palabra.",
    FLEXION: "La palabra es la correcta, pero no la forma.",
    EQUIVOCADA: "Aquí hace falta otra palabra.",
    SOBRA: "Esta palabra sobra.",
    ORDEN: "Estas palabras van en otro orden.",
    FALTA: "Falta una palabra antes de esta.",
}


def _errores_de(texto, n, pesos, rnd):
    """n errores colgados de palabras reales del texto, sin solaparse."""
    pals = [p for p in _palabras(texto) if len(p[0]) > 2]
    rnd.shuffle(pals)
    fuera, usadas = [], set()
    for palabra, ini, fin in pals:
        if len(fuera) >= n:
            break
        if any(ini < b and a < fin for a, b in usadas):
            continue
        clase = rnd.choices(list(pesos), weights=list(pesos.values()))[0]
        frag, corr = CAMBIOS[clase](palabra)
        # La clase la decide la misma función que en producción, a partir del
        # par (fragmento, corrección). Si la pusiera yo a mano, la demo sería
        # coherente consigo misma pero no con el sistema: `reparto_de_ejercicios`
        # tampoco lee `error_class`, reclasifica.
        real = clase_de_error(frag, corr, CATEGORIA[clase])
        usadas.add((ini, fin))
        fuera.append({"start": ini, "end": fin, "fragment": frag, "correction": corr,
                      "error_class": real, "system_type": CATEGORIA[clase],
                      "description": DESCRIPCION.get(real, DESCRIPCION[clase])})
    return sorted(fuera, key=lambda e: e["start"])


# Perfiles: cuántos errores por 100 palabras al principio y al final. Tres
# alumnos mejoran, dos empeoran y el resto se quedan igual; si todos fueran
# iguales no se distinguiría un fallo de dibujo de un dato soso.
PERFILES = [
    ("mejora mucho", 11.0, 4.0), ("mejora mucho", 10.0, 4.5),
    ("mejora", 9.0, 6.0),
    ("empeora", 5.0, 8.5), ("empeora", 6.0, 9.0),
    ("plano", 7.0, 7.0), ("plano", 8.0, 7.5), ("plano", 6.5, 6.8),
    ("plano", 9.5, 9.0), ("plano", 4.0, 4.2), ("plano", 12.0, 11.5),
    ("pocas", 7.0, 7.0),
]

NOMBRES = ["Lucía", "Mateo", "Sofía", "Hugo", "Martina", "Leo",
           "Valeria", "Bruno", "Emma", "Dylan", "Noa", "Izan"]
APELLIDOS = ["García", "Fernández", "López", "Martín", "Ruiz", "Moreno",
             "Jiménez", "Alonso", "Navarro", "Castro", "Gil", "Vargas"]


def limpiar(db):
    alumnos = db.query(User).filter(User.email.like(f"%{MARCA_CORREO}")).all()
    cursos = db.query(Course).filter(Course.name == MARCA_CURSO).all()
    ids = [a.id for a in alumnos]
    n_ses = 0
    if ids:
        for s in db.query(ExerciseSession).filter(ExerciseSession.user_id.in_(ids)).all():
            # Los errores y los ejercicios cuelgan de la redacción y de la
            # sesión; se borran a mano porque el esquema no declara cascada.
            if s.essay:
                db.query(DetectedError).filter(
                    DetectedError.essay_id_fk == s.essay.id).delete(synchronize_session=False)
                db.delete(s.essay)
            db.query(SessionExercise).filter(
                SessionExercise.session_id == s.id).delete(synchronize_session=False)
            db.delete(s)
            n_ses += 1
        db.query(CourseEnrollment).filter(
            CourseEnrollment.student_id.in_(ids)).delete(synchronize_session=False)
    for c in cursos:
        db.delete(c)
    for a in alumnos:
        db.delete(a)
    db.commit()
    return len(alumnos), len(cursos), n_ses


def sembrar(db, profesor, semilla):
    rnd = random.Random(semilla)
    curso = Course(name=MARCA_CURSO, teacher_id=profesor.id,
                   description="Datos inventados para probar el informe. No son de nadie.")
    db.add(curso)
    db.flush()

    hoy = datetime.now()
    clave = hash_password(CLAVE)
    resumen = []

    for i, (perfil, e100_ini, e100_fin) in enumerate(PERFILES):
        nombre = f"{NOMBRES[i]} {APELLIDOS[i]}"
        alumno = User(email=f"demo-alumno-{i + 1:02d}{MARCA_CORREO}",
                      password_hash=clave, name=nombre, role="student")
        db.add(alumno)
        db.flush()
        db.add(CourseEnrollment(course_id=curso.id, student_id=alumno.id,
                                enrolled_at=hoy - timedelta(weeks=9)))

        # El alumno «pocas» se queda en dos redacciones: es el caso de
        # «todavía no hay con qué comparar» en los paneles de grupo.
        n_textos = 2 if perfil == "pocas" else rnd.choice([4, 4, 5])
        for k in range(n_textos):
            # De la primera a la última se interpola el e100, que es lo que el
            # panel 1 tiene que enseñar.
            avance = k / max(1, n_textos - 1)
            e100 = e100_ini + (e100_fin - e100_ini) * avance
            texto = _limpio(TEXTOS[(i + k) % len(TEXTOS)])
            n_pal = len(texto.split())
            n_err = max(0, round(n_pal * e100 / 100 + rnd.uniform(-1.5, 1.5)))

            # Cada alumno falla en lo suyo, que si no los doce perfiles salen
            # iguales y el panel 1 no distingue a nadie.
            pesos = {c: 1.0 for c in CLASES}
            for c in rnd.sample(list(CLASES), 2):
                pesos[c] = 4.0
            pesos[ORTOGRAFIA] = 3.0 if i % 3 == 0 else 1.0
            errores = _errores_de(texto, n_err, pesos, rnd)

            fecha = hoy - timedelta(weeks=8) + timedelta(days=k * 12, hours=rnd.randint(8, 19))
            ses = ExerciseSession(
                user_id=alumno.id, course_id=curso.id, attempt=1,
                topic=CONSIGNAS[(i + k) % len(CONSIGNAS)],
                exercise_type="writing", created_at=fecha,
                responses=json.dumps({"version": 2,
                                      "correction": {"errors_count": len(errores)}}))
            db.add(ses)
            db.flush()

            # Una de cada ocho se guarda sin recuento: pasa en producción
            # cuando el modelo no devuelve la lista, y el panel tiene que decir
            # «no registrados» en vez de cero. Nulo no es cero.
            sin_recuento = (i + k) % 8 == 3
            essay = Essay(
                session_id=ses.id, user_id=alumno.id, attempt=1,
                original_text=texto, writing_prompt=ses.topic,
                level=rnd.choice(["B1", "B1", "B2"]), word_count=n_pal,
                error_count=None if sin_recuento else len(errores), created_at=fecha)
            db.add(essay)
            db.flush()
            if not sin_recuento:
                for pos, e in enumerate(errores):
                    db.add(DetectedError(essay_id_fk=essay.id, position=pos,
                                         created_at=fecha, **e))

            # Los ejercicios se reparten con la función de verdad, no a ojo: el
            # panel 2 compara el reparto de errores con el de ejercicios, y si
            # aquí inventara el reparto, el panel no diría nada real.
            rep = reparto_de_ejercicios(
                [{"error": e["fragment"], "correction": e["correction"],
                  "type": e["system_type"]} for e in errores], n_pal)
            aciertos = 0
            for j, clase in enumerate(rep["clases"]):
                for q in range(3):
                    acierta = rnd.random() < 0.65
                    aciertos += acierta
                    db.add(SessionExercise(
                        session_id=ses.id, order_index=j * 3 + q,
                        question=f"[{clase}] Choose the correct option ({q + 1}).",
                        correct_answer="B", student_answer="B" if acierta else "A",
                        is_correct=1 if acierta else 0, score=1.0 if acierta else 0.0,
                        exercise_type="multiple_choice", skill=clase, target_class=clase,
                        created_at=fecha))

            # La nota de la sesión sale de los aciertos que acaban de
            # generarse, no de un número suelto: la tabla del curso la promedia
            # y el porcentaje del informe la recalcula de los ítems, así que si
            # la inventara aquí las dos cifras se contradirían en pantalla.
            n_items = len(rep["clases"]) * 3
            ses.score = round(aciertos / n_items * 100, 2) if n_items else None
        resumen.append((nombre, perfil, n_textos))
    db.commit()
    return curso, resumen


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--limpiar", action="store_true", help="borra la demo y sale")
    p.add_argument("--profesor", help="correo del profesor dueño del curso")
    p.add_argument("--semilla", type=int, default=7)
    p.add_argument("--sin-copia", action="store_true", help="no dejar copia de la base")
    a = p.parse_args()

    # La ruta sale del motor y no de DB_PATH, porque DATABASE_URL puede estar
    # apuntando a otro sitio y entonces se copiaría la base equivocada.
    en_uso = engine.url.database if engine.url.get_backend_name() == "sqlite" else None
    if not a.sin_copia and en_uso and os.path.exists(en_uso):
        copia = f"{en_uso}.{datetime.now():%Y%m%d_%H%M%S}.bak"
        shutil.copy2(en_uso, copia)
        print(f"  copia de la base en {copia}")

    db = SessionLocal()
    try:
        n_al, n_cur, n_ses = limpiar(db)
        if n_al or n_cur:
            print(f"  demo anterior borrada: {n_al} alumnos, {n_cur} cursos, {n_ses} sesiones")
        if a.limpiar:
            return

        q = db.query(User).filter(User.role == "teacher")
        profe = q.filter(User.email == a.profesor).first() if a.profesor else q.first()
        if not profe:
            print("  no hay ningún profesor en la base con ese correo.", file=sys.stderr)
            print("  profesores:", [u.email for u in q.all()], file=sys.stderr)
            sys.exit(1)

        curso, resumen = sembrar(db, profe, a.semilla)
        print(f"  curso «{curso.name}» (id {curso.id}) de {profe.email}")
        for nombre, perfil, n in resumen:
            print(f"    {nombre:<20} {perfil:<13} {n} redacciones")
        print(f"  clave de todos los alumnos: {CLAVE}")
    finally:
        db.close()


if __name__ == "__main__":
    main()

"""
Aísla la suite de la base de desarrollo. Lo importa cada fichero de prueba.

Esto existe porque la protección anterior era un accidente. Cada fichero fijaba
DATABASE_URL por su cuenta justo antes de importar la aplicación, y como el
engine se construye en el PRIMER import de models.database, mandaba el fichero
que `unittest discover` cargase primero. Mientras ese fue test_api.py todo
funcionó. El día que se añadió un test_alumno.py —que alfabéticamente va
delante y no fijaba nada— la suite entera pasó a escribir en
backend/instance/teacher_ai.db, la base con la que se trabaja. No fue
inofensivo: dejó allí cientos de usuarios y decenas de cursos de prueba.

La ruta se calcula igual la pida quien la pida, así que ya no importa el orden
de carga. Lleva el PID para que dos suites a la vez no se pisen, y se borra al
importarse —una sola vez por proceso, porque los módulos se cachean— para que
una ejecución no herede los datos de la anterior.

No se usa un paquete con __init__.py: `unittest discover -s tests` carga los
módulos sueltos y no llegaría a importarlo.
"""
import os
import sys
import tempfile

# El propio entorno pone backend/ en la ruta de importación: es lo primero que
# carga cada prueba, así que no puede dar por hecho que alguien lo haya hecho.
_BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _BACKEND not in sys.path:
    sys.path.insert(0, _BACKEND)

RUTA = os.path.join(tempfile.gettempdir(), f"teacherai_pruebas_{os.getpid()}.db")
if os.path.exists(RUTA):
    os.remove(RUTA)

os.environ["DATABASE_URL"] = f"sqlite:///{RUTA}"
os.environ.setdefault("JWT_SECRET_KEY", "clave-de-pruebas-de-al-menos-32-caracteres!")
os.environ.setdefault("OPENAI_API_KEY", "test")

# La base se deja creada y sellada aquí, y no en el primer fichero que use
# `create_all`. De lo contrario la revisión en que queda sellada depende de
# quién llegue antes: si gana un fichero que crea las tablas a mano, la
# aplicación se niega a arrancar después con EsquemaDesfasado.
os.environ.setdefault("SEED_DEMO_COURSE", "false")

import models.database as _md  # noqa: E402

_md.init_db()

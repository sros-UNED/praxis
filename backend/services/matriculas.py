"""
Quién cuenta como alumno de un curso.

Está aparte y en un solo sitio porque la regla se aplica en cinco lugares
—la tabla de alumnos, las estadísticas del curso, el resumen del profesor, los
informes de progreso y la comparación con la clase— y si cada uno la escribiera
por su cuenta acabarían discrepando: el profesor vería doce alumnos en una
pantalla y trece en otra.

La regla: cuenta quien está matriculado Y tiene rol de alumno.

El segundo requisito no sobra. Un profesor puede matricularse en su propio
curso para probar la herramienta antes de ponerla delante de una clase, que es
algo que conviene que haga; pero sus redacciones de prueba no pueden entrar en
las medias del grupo ni en la nube de puntos con la que se compara a los
chavales. La aplicación no se lo impide y el dato resultante sería falso sin
que nada lo delatara.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from models.database import CourseEnrollment, User

ROL_ALUMNO = "student"


def matriculas_de_alumnos(db: Session, course_id: int) -> list[CourseEnrollment]:
    """Las matrículas del curso que son de alumnos, con la fecha de alta."""
    return (db.query(CourseEnrollment)
            .join(User, User.id == CourseEnrollment.student_id)
            .filter(CourseEnrollment.course_id == course_id,
                    User.role == ROL_ALUMNO)
            .all())


def alumnos_del_curso(db: Session, course_id: int) -> list[User]:
    """Los usuarios alumnos matriculados en el curso."""
    return (db.query(User)
            .join(CourseEnrollment, CourseEnrollment.student_id == User.id)
            .filter(CourseEnrollment.course_id == course_id,
                    User.role == ROL_ALUMNO)
            .all())

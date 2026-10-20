"""matriculas que faltan de antes del arreglo del registro

Revision ID: 71de9754c3ae
Revises: 65204bff72bc
Create Date: 2026-10-20 09:40:51.015083

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '71de9754c3ae'
down_revision: Union[str, Sequence[str], None] = '65204bff72bc'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """
    Crea las filas de course_enrollments que faltan.

    El registro de alumnos guardaba el nombre del curso en users.course pero no
    creaba la matricula, asi que el profesor no veia al alumno en su curso. El
    bug esta corregido en services/auth_service.py, que ahora crea la fila al
    registrar, pero las cuentas creadas antes siguen sin ella.

    Hasta ahora esto se reparaba en cada arranque desde init_db(), recorriendo
    todos los alumnos cada vez. Es una correccion de datos de una sola vez, no
    algo que deba ejecutarse indefinidamente, asi que vive aqui.

    Se escribe en SQL y no con los modelos a proposito: una migracion tiene que
    seguir funcionando dentro de un año, cuando los modelos hayan cambiado.
    """
    op.execute("""
        INSERT INTO course_enrollments (course_id, student_id, enrolled_at)
        SELECT c.id, u.id, CURRENT_TIMESTAMP
          FROM users u
          JOIN courses c ON c.name = u.course
         WHERE u.role = 'student'
           AND u.course IS NOT NULL
           AND NOT EXISTS (
               SELECT 1 FROM course_enrollments e
                WHERE e.course_id = c.id AND e.student_id = u.id)
    """)


def downgrade() -> None:
    """
    No se deshace.

    Revertir significaria borrar matriculas sin poder distinguir las que creo
    esta migracion de las que el alumno o el profesor crearon despues. Entre
    dejar una matricula de mas y borrar una buena, lo primero.
    """
    pass

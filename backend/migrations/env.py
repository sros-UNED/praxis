"""
Entorno de migraciones de TeacherAI.

Dos cosas se resuelven aqui y no en alembic.ini:

  - La URL de la base de datos sale de la MISMA fuente que usa la aplicacion
    (models.database.DATABASE_URL, que respeta la variable de entorno
    DATABASE_URL y cae a sqlite en instance/). Asi no hay dos sitios donde
    configurar lo mismo y no se puede migrar una base distinta de la que la
    aplicacion usa. Se puede forzar otra con `-x url=...` para pruebas.
  - `target_metadata` apunta a Base.metadata, que es lo que permite a
    `alembic revision --autogenerate` comparar los modelos con el esquema real.

Con SQLite ademas hace falta `render_as_batch`: SQLite no sabe hacer ALTER TABLE
para casi nada, y el modo batch recrea la tabla por detras cuando toca.
"""

import os
import sys
from logging.config import fileConfig

from sqlalchemy import engine_from_config
from sqlalchemy import pool

from alembic import context

# El directorio del backend, para poder importar los modelos de la aplicacion
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.database import Base, DATABASE_URL  # noqa: E402

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# La URL de la aplicacion manda sobre la del .ini; `-x url=...` manda sobre ambas
_url = context.get_x_argument(as_dictionary=True).get("url") or DATABASE_URL
config.set_main_option("sqlalchemy.url", _url)

# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata

# other values from the config, defined by the needs of env.py,
# can be acquired:
# my_important_option = config.get_main_option("my_important_option")
# ... etc.


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.

    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=url.startswith("sqlite"),
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode.

    In this scenario we need to create an Engine
    and associate a connection with the context.

    """
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=connection.dialect.name == "sqlite",
            compare_type=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()

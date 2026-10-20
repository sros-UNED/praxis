#!/bin/sh
# Arranque del backend dentro del contenedor.
#
# Pone la base al dia ANTES de levantar gunicorn, y esto es a proposito: la
# aplicacion aborta el arranque si el esquema esta por detras de las
# migraciones, de modo que sin esto un `git pull` con una migracion nueva deja
# el servicio caido hasta que alguien entre a ejecutar alembic a mano. En un
# centro educativo eso no va a pasar.
#
# Se hace aqui y no dentro de la aplicacion porque gunicorn arranca cuatro
# workers: si cada uno intentara migrar habria cuatro procesos tocando el
# esquema a la vez. Aqui es un solo proceso y una sola vez.
#
# `set -e` es lo que impide arrancar con la base a medias: si la migracion
# falla, el contenedor muere y se ve en los logs, que es mucho mejor que un
# servicio en pie sobre un esquema a medio migrar.
set -e

echo "[arranque] aplicando migraciones pendientes..."
alembic upgrade head

echo "[arranque] levantando gunicorn"
exec "$@"

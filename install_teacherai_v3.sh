#!/usr/bin/env bash
# =============================================================================
# install_teacherai_v3.sh
#
# Instala y configura "teacherai_V3" (backend Flask + frontend) en:
#   /Users/salvador/GitHub/teacherai_V3
#
# A diferencia de la primera versión, este script NO se limita a avisar de lo
# que falta: instala automáticamente con Homebrew lo que no encuentre
# (Python 3.12, Node 20, PostgreSQL 16). Lo único que necesitas tener ya
# instalado es Homebrew (https://brew.sh) — eso sí requiere confirmación
# manual tuya y no se puede automatizar de forma segura.
#
# Clona el repositorio (git@bitbucket.org:uned-javi/teacherai.git) dentro de
#   /Users/salvador/GitHub/teacherai_V3
# Si esa carpeta ya tiene un repo clonado, no vuelve a clonar.
#
# Uso:
#   chmod +x install_teacherai_v3.sh
#   ./install_teacherai_v3.sh
# =============================================================================

set -uo pipefail

# ----------------------------- Configuración -------------------------------

TARGET_DIR="${TARGET_DIR:-/Users/salvador/GitHub/teacherai_V3}"
REPO_URL="${REPO_URL:-git@bitbucket.org:uned-javi/teacherai.git}"
BACKEND_DIR_NAME="${BACKEND_DIR_NAME:-backend}"
FRONTEND_DIR_NAME="${FRONTEND_DIR_NAME:-frontend}"
VENV_NAME="${VENV_NAME:-teacher}"   # nombre del entorno virtual Python
PYTHON_MIN_VERSION="3.12"
NODE_MIN_VERSION="20"

# ----------------------------- Utilidades -----------------------------------

RED="\033[0;31m"; GREEN="\033[0;32m"; YELLOW="\033[0;33m"; BLUE="\033[0;34m"; NC="\033[0m"

info()  { echo -e "${BLUE}[INFO]${NC} $1"; }
ok()    { echo -e "${GREEN}[ OK ]${NC} $1"; }
warn()  { echo -e "${YELLOW}[WARN]${NC} $1"; }
fail()  { echo -e "${RED}[FAIL]${NC} $1"; exit 1; }

version_ge() {
    # Devuelve 0 (true) si $1 >= $2, comparando versiones tipo "3.12.1"
    [ "$(printf '%s\n%s\n' "$2" "$1" | sort -V | head -n1)" = "$2" ]
}

# ----------------------------- 0. Homebrew -----------------------------------

info "Comprobando Homebrew..."
command -v brew >/dev/null 2>&1 || fail "Homebrew no está instalado. Instálalo primero desde https://brew.sh y vuelve a ejecutar este script (este paso sí requiere confirmación manual tuya)."
ok "Homebrew encontrado: $(brew --version | head -n1)"

# Evita que brew se quede colgado pidiendo confirmación [y/n] cuando una
# instalación implica actualizar varias dependencias.
export NONINTERACTIVE=1

CLT_HINT="Si el error menciona 'Command Line Tools are too outdated', actualízalas con:
    sudo rm -rf /Library/Developer/CommandLineTools
    sudo xcode-select --install
y vuelve a ejecutar este script."

# ----------------------------- 1. Git -----------------------------------------

if ! command -v git >/dev/null 2>&1; then
    info "Git no encontrado. Instalando con Homebrew..."
    brew install git || fail "No se pudo instalar git.
$CLT_HINT"
fi
ok "Git encontrado: $(git --version)"

# ----------------------------- 2. Python >= 3.12 -------------------------------

find_python() {
    local candidates=(
        python3.13
        python3.12
        python3
        /opt/homebrew/opt/python@3.12/bin/python3.12
        /opt/homebrew/bin/python3.12
        /usr/local/opt/python@3.12/bin/python3.12
        /usr/local/bin/python3.12
    )
    for candidate in "${candidates[@]}"; do
        if command -v "$candidate" >/dev/null 2>&1; then
            local v
            v=$("$candidate" -c 'import sys; print(".".join(map(str, sys.version_info[:3])))' 2>/dev/null || true)
            [ -z "$v" ] && continue
            if version_ge "$v" "$PYTHON_MIN_VERSION"; then
                echo "$(command -v "$candidate")|$v"
                return 0
            fi
        fi
    done
    return 1
}

PYTHON_BIN=""
PY_VERSION=""
if result=$(find_python); then
    PYTHON_BIN="${result%%|*}"
    PY_VERSION="${result##*|}"
else
    info "No se encontró Python >= $PYTHON_MIN_VERSION. Instalando python@3.12 con Homebrew..."
    brew install python@3.12 || fail "No se pudo instalar python@3.12.
$CLT_HINT"
    if result=$(find_python); then
        PYTHON_BIN="${result%%|*}"
        PY_VERSION="${result##*|}"
    else
        fail "Se instaló python@3.12 pero no se encontró en el PATH. Prueba a abrir una nueva terminal y relanzar el script."
    fi
fi
ok "Python $PY_VERSION en $PYTHON_BIN (>= $PYTHON_MIN_VERSION)"

# ----------------------------- 3. Node >= 20 -----------------------------------

find_node() {
    local candidates=(
        node
        /opt/homebrew/opt/node@20/bin/node
        /opt/homebrew/bin/node
        /usr/local/opt/node@20/bin/node
        /usr/local/bin/node
    )
    for candidate in "${candidates[@]}"; do
        if command -v "$candidate" >/dev/null 2>&1; then
            local v
            v=$("$candidate" -v 2>/dev/null | sed 's/^v//')
            [ -z "$v" ] && continue
            if version_ge "$v" "$NODE_MIN_VERSION"; then
                echo "$(command -v "$candidate")|$v"
                return 0
            fi
        fi
    done
    return 1
}

NODE_BIN=""
NODE_VERSION=""
if result=$(find_node); then
    NODE_BIN="${result%%|*}"
    NODE_VERSION="${result##*|}"
else
    info "No se encontró Node.js >= $NODE_MIN_VERSION. Instalando node@20 con Homebrew..."
    brew install node@20 || fail "No se pudo instalar node@20.
$CLT_HINT"
    brew link --overwrite --force node@20 >/dev/null 2>&1 || true
    if result=$(find_node); then
        NODE_BIN="${result%%|*}"
        NODE_VERSION="${result##*|}"
    else
        fail "Se instaló node@20 pero no se encontró en el PATH. Prueba a abrir una nueva terminal y relanzar el script."
    fi
fi
# npm debería venir con node; usamos el npm del mismo prefijo si es posible
NODE_PREFIX_BIN="$(dirname "$NODE_BIN")"
if [ -x "$NODE_PREFIX_BIN/npm" ]; then
    NPM_BIN="$NODE_PREFIX_BIN/npm"
else
    NPM_BIN="npm"
fi
ok "Node.js $NODE_VERSION en $NODE_BIN (>= $NODE_MIN_VERSION)"

# ----------------------------- 4. PostgreSQL 16 ---------------------------------
# Sí, hace falta: se instala y se arranca el servicio automáticamente.
# OJO: postgresql@16 es "keg-only" en Homebrew: aunque se instale bien, NO se
# enlaza al PATH por defecto, así que buscamos el binario por ruta directa en
# vez de fiarnos de "command -v psql".

find_psql() {
    local candidates=(
        psql
        /opt/homebrew/opt/postgresql@16/bin/psql
        /usr/local/opt/postgresql@16/bin/psql
    )
    for candidate in "${candidates[@]}"; do
        if command -v "$candidate" >/dev/null 2>&1; then
            echo "$(command -v "$candidate")"
            return 0
        fi
    done
    return 1
}

PSQL_BIN=""
PSQL_BIN=$(find_psql) || true
if [ -z "$PSQL_BIN" ]; then
    info "PostgreSQL no encontrado. Instalando postgresql@16 con Homebrew..."
    brew install postgresql@16 || fail "No se pudo instalar postgresql@16.
$CLT_HINT"
    PSQL_BIN=$(find_psql) || true
fi

if [ -n "$PSQL_BIN" ]; then
    ok "PostgreSQL encontrado: $("$PSQL_BIN" --version)"
    PSQL_DIR="$(dirname "$PSQL_BIN")"
    case ":$PATH:" in
        *":$PSQL_DIR:"*) ;;
        *) export PATH="$PSQL_DIR:$PATH" ;;
    esac
else
    warn "postgresql@16 se instaló pero no se encontró el binario 'psql' en las rutas habituales. Ejecuta 'brew info postgresql@16' para ver dónde quedó."
fi

info "Arrancando el servicio de PostgreSQL (brew services)..."
brew services start postgresql@16 || warn "No se pudo arrancar postgresql@16 automáticamente. Arráncalo a mano con: brew services start postgresql@16"

if [ -n "${PSQL_DIR:-}" ] && [ -f "$HOME/.zshrc" ] && ! grep -q "postgresql@16/bin" "$HOME/.zshrc" 2>/dev/null; then
    warn "psql no está en tu PATH permanente (solo en esta ejecución). Para tenerlo en cualquier terminal nueva, añade a $HOME/.zshrc:"
    echo "    export PATH=\"$PSQL_DIR:\$PATH\""
fi

# ----------------------------- 5. Docker (opcional) ------------------------------

if command -v docker >/dev/null 2>&1; then
    ok "Docker encontrado: $(docker --version)"
else
    warn "Docker no encontrado (opcional, solo para despliegue). Si lo necesitas: brew install --cask docker"
fi

# ----------------------------- 6. Clonar el repositorio ----------------------------

mkdir -p "$TARGET_DIR"
cd "$TARGET_DIR"

if [ -d ".git" ] && git rev-parse HEAD >/dev/null 2>&1; then
    ok "Ya existe un repositorio git en $TARGET_DIR con contenido, se omite el clonado."
else
    if [ -d ".git" ]; then
        warn "Hay un .git en $TARGET_DIR pero sin commits (un clonado anterior quedó a medias). Se vuelve a intentar."
        rm -rf .git
    fi
    info "Clonando $REPO_URL en $TARGET_DIR ..."
    # No usamos "git clone" a secas: falla si la carpeta no está vacía, y aquí
    # puede haber restos de una ejecución anterior (teacher/, .env). En su
    # lugar, inicializamos el repo en el sitio y traemos el código encima,
    # sin tocar nada que no forme parte del repositorio.
    git init -q
    git remote add origin "$REPO_URL"
    git fetch origin || fail "No se pudo conectar con $REPO_URL. Comprueba tu acceso SSH a Bitbucket (prueba: ssh -T git@bitbucket.org)."
    DEFAULT_BRANCH=$(git remote show origin 2>/dev/null | sed -n 's/.*HEAD branch: //p')
    [ -z "$DEFAULT_BRANCH" ] && DEFAULT_BRANCH="main"
    git checkout -f -B "$DEFAULT_BRANCH" "origin/$DEFAULT_BRANCH" || fail "No se pudo hacer checkout de origin/$DEFAULT_BRANCH."
    ok "Repositorio clonado (rama $DEFAULT_BRANCH)."
fi

if [ ! -d "$BACKEND_DIR_NAME" ] && [ ! -d "$FRONTEND_DIR_NAME" ]; then
    warn "No se encuentran las carpetas '$BACKEND_DIR_NAME' ni '$FRONTEND_DIR_NAME' dentro de $TARGET_DIR. Revisa la estructura del repo clonado."
fi

# ----------------------------- 7. Entorno virtual Python ---------------------

if [ ! -d "$VENV_NAME" ]; then
    info "Creando entorno virtual Python ($VENV_NAME) con $PYTHON_BIN ..."
    "$PYTHON_BIN" -m venv "$VENV_NAME"
    ok "Entorno virtual creado."
else
    ok "Entorno virtual '$VENV_NAME' ya existe."
fi

# shellcheck disable=SC1091
source "$VENV_NAME/bin/activate"
ok "Entorno virtual '$VENV_NAME' activado."

# ----------------------------- 8. Backend ------------------------------------

if [ -d "$BACKEND_DIR_NAME" ]; then
    info "Instalando dependencias del backend..."
    pip install --upgrade pip
    if [ -f "$BACKEND_DIR_NAME/requirements.txt" ]; then
        pip install -r "$BACKEND_DIR_NAME/requirements.txt"
        ok "Dependencias del backend instaladas."
    else
        warn "No se encontró $BACKEND_DIR_NAME/requirements.txt, se omite."
    fi
else
    warn "No se encontró la carpeta '$BACKEND_DIR_NAME'. Se omite instalación de backend."
fi

# ----------------------------- 9. Variables de entorno -----------------------

ENV_FILE="$TARGET_DIR/.env"
if [ ! -f "$ENV_FILE" ]; then
    info "Creando plantilla .env ..."
    cat > "$ENV_FILE" <<'EOF'
OPENAI_API_KEY=
JWT_SECRET_KEY=
FLASK_DEBUG=True
CORS_ORIGINS=http://localhost:8080
EOF
    ok "Plantilla .env creada en $ENV_FILE — rellena tus claves antes de arrancar el backend."
else
    ok "Ya existe un .env, no se sobrescribe."
fi

# ----------------------------- 10. Frontend -----------------------------------

if [ -d "$FRONTEND_DIR_NAME" ]; then
    info "Instalando dependencias del frontend..."
    (cd "$FRONTEND_DIR_NAME" && "$NPM_BIN" install)
    ok "Dependencias del frontend instaladas."
else
    warn "No se encontró la carpeta '$FRONTEND_DIR_NAME'. Se omite instalación de frontend."
fi

# ----------------------------- 11. Resumen final -------------------------------

echo ""
ok "Instalación completada en: $TARGET_DIR"
echo ""
echo -e "${BLUE}Antes de arrancar:${NC}"
echo "  - Edita $ENV_FILE y añade tu OPENAI_API_KEY y JWT_SECRET_KEY."
echo ""
echo -e "${BLUE}Para arrancar el backend:${NC}"
echo "  cd $TARGET_DIR"
echo "  source $VENV_NAME/bin/activate"
echo "  cd $BACKEND_DIR_NAME && python hello.py"
echo "  -> http://localhost:5000"
echo ""
echo -e "${BLUE}Para arrancar el frontend (en otra terminal):${NC}"
echo "  cd $TARGET_DIR/$FRONTEND_DIR_NAME"
echo "  npm run dev"
echo "  -> http://localhost:8080"
echo ""

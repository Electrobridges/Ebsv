#!/usr/bin/env bash
set -e

# ==============================================================================
# 🖼️ EBSV (ElectroBridges Solution Visor) - Installation Script
# Desarrollado por Daniel Puentes (ElectroBridges)
# ==============================================================================

# Colors
CLR_RESET="\033[0m"
CLR_BOLD="\033[1m"
CLR_GREEN="\033[1;32m"
CLR_CYAN="\033[1;36m"
CLR_YELLOW="\033[1;33m"
CLR_RED="\033[1;31m"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INSTALL_PREFIX="${HOME}/.local"
APP_DATA_DIR="${INSTALL_PREFIX}/share/ebsv"
VENV_DIR="${APP_DATA_DIR}/venv"
BIN_DIR="${INSTALL_PREFIX}/bin"
APPS_DIR="${INSTALL_PREFIX}/share/applications"
ICONS_SCALABLE="${INSTALL_PREFIX}/share/icons/hicolor/scalable/apps"
ICONS_256="${INSTALL_PREFIX}/share/icons/hicolor/256x256/apps"

echo -e "${CLR_CYAN}${CLR_BOLD}"
echo "======================================================================"
echo "    🖼️  EBSV (ElectroBridges Solution Visor) - Instalador          "
echo "    Desarrollado por Daniel Puentes (ElectroBridges)                  "
echo "======================================================================"
echo -e "${CLR_RESET}"

# 1. Check Python
echo -e "${CLR_BOLD}🔍 [1/5] Comprobando entorno Python...${CLR_RESET}"
if command -v python3 >/dev/null 2>&1; then
    PY_VER="$(python3 --version)"
    echo -e "   ${CLR_GREEN}✓${CLR_RESET} Detectado: ${PY_VER}"
else
    echo -e "   ${CLR_RED}✗ Error: Python 3 no está instalado.${CLR_RESET}" >&2
    exit 1
fi

# 2. Create target directories
echo -e "${CLR_BOLD}📁 [2/5] Creando directorios de instalación...${CLR_RESET}"
mkdir -p "${BIN_DIR}" "${APPS_DIR}" "${APP_DATA_DIR}" "${ICONS_SCALABLE}" "${ICONS_256}"
echo -e "   ${CLR_GREEN}✓${CLR_RESET} Directorios listos en ${INSTALL_PREFIX}"

# 3. Create isolated virtual environment and install EBSV
echo -e "${CLR_BOLD}📦 [3/5] Instalando dependencias y EBSV...${CLR_RESET}"
if command -v uv >/dev/null 2>&1; then
    echo -e "   ⚡ Usando ${CLR_CYAN}uv${CLR_RESET} para instalación ultrarrápida..."
    uv venv "${VENV_DIR}" --allow-existing --quiet
    uv pip install --python "${VENV_DIR}/bin/python" "${SCRIPT_DIR}" --quiet
else
    echo -e "   ⚙️ Usando ${CLR_CYAN}python3 -m venv${CLR_RESET} y pip..."
    python3 -m venv "${VENV_DIR}"
    "${VENV_DIR}/bin/pip" install --upgrade pip --quiet
    "${VENV_DIR}/bin/pip" install "${SCRIPT_DIR}" --quiet
fi
echo -e "   ${CLR_GREEN}✓${CLR_RESET} Paquete EBSV instalado en ${VENV_DIR}"

# 4. Create launcher executable in ~/.local/bin
echo -e "${CLR_BOLD}🚀 [4/5] Creando ejecutable en ${BIN_DIR}/ebsv...${CLR_RESET}"
cat << 'LAUNCHER_EOF' > "${BIN_DIR}/ebsv"
#!/usr/bin/env bash
# ElectroBridges Solution Visor (EBSV) launcher

VENV_PYTHON="${HOME}/.local/share/ebsv/venv/bin/python"

if [[ ! -f "${VENV_PYTHON}" ]]; then
    echo "Error: EBSV virtual environment not found at ${VENV_PYTHON}" >&2
    exit 1
fi

# Default to Wayland if running inside a Wayland compositor
if [[ -n "${WAYLAND_DISPLAY}" || "${XDG_SESSION_TYPE}" == "wayland" ]]; then
    export QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-wayland;xcb}"
fi

exec "${VENV_PYTHON}" -m ebsv.cli "$@"
LAUNCHER_EOF

chmod +x "${BIN_DIR}/ebsv"
echo -e "   ${CLR_GREEN}✓${CLR_RESET} Ejecutable listo: ${BIN_DIR}/ebsv"

# 5. Install desktop entry with absolute Exec path and icons
echo -e "${CLR_BOLD}🎨 [5/5] Integrando en el escritorio y asociando como visor predeterminado...${CLR_RESET}"

# Create desktop file with full path to binary so GUI file managers can always find it
sed "s|^Exec=.*|Exec=${BIN_DIR}/ebsv %U|" "${SCRIPT_DIR}/ebsv.desktop" > "${APPS_DIR}/ebsv.desktop"
chmod +x "${APPS_DIR}/ebsv.desktop"

if [[ -f "${SCRIPT_DIR}/assets/ebsv.svg" ]]; then
    cp "${SCRIPT_DIR}/assets/ebsv.svg" "${ICONS_SCALABLE}/ebsv.svg"
fi
if [[ -f "${SCRIPT_DIR}/assets/ebsv.png" ]]; then
    cp "${SCRIPT_DIR}/assets/ebsv.png" "${ICONS_256}/ebsv.png"
fi

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "${APPS_DIR}" >/dev/null 2>&1 || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -q -t -f "${INSTALL_PREFIX}/share/icons/hicolor" >/dev/null 2>&1 || true
fi

# Set EBSV as default viewer for all standard image formats
if command -v xdg-mime >/dev/null 2>&1; then
    IMAGE_MIMES=(
        "image/png"
        "image/jpeg"
        "image/jpg"
        "image/webp"
        "image/gif"
        "image/bmp"
        "image/svg+xml"
        "image/tiff"
        "image/avif"
        "image/heic"
        "image/heif"
        "image/jxl"
        "image/x-portable-pixmap"
        "image/x-portable-bitmap"
        "image/x-portable-graymap"
    )
    for mime in "${IMAGE_MIMES[@]}"; do
        xdg-mime default ebsv.desktop "$mime" >/dev/null 2>&1 || true
    done
    echo -e "   ${CLR_GREEN}✓${CLR_RESET} EBSV establecido como visor predeterminado para imágenes."
fi

echo -e "   ${CLR_GREEN}✓${CLR_RESET} Entrada de escritorio e iconos registrados."

# Check PATH
if [[ ":$PATH:" != *":${BIN_DIR}:"* ]]; then
    echo -e "\n${CLR_YELLOW}⚠️  Nota: Asegúrate de tener '${BIN_DIR}' en tu variable \$PATH.${CLR_RESET}"
    echo -e "   Añade la siguiente línea a tu ~/.bashrc o ~/.zshrc:"
    echo -e "   ${CLR_CYAN}export PATH=\"\$HOME/.local/bin:\$PATH\"${CLR_RESET}"
fi

echo -e "\n${CLR_GREEN}${CLR_BOLD}✨ ¡Instalación y configuración completada con éxito! ✨${CLR_RESET}"
echo -e "Ahora cualquier imagen abierta desde tu gestor de archivos o terminal se abrirá con EBSV."

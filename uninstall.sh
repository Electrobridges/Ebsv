#!/usr/bin/env bash
set -e

# Colors
CLR_RESET="\033[0m"
CLR_BOLD="\033[1m"
CLR_GREEN="\033[1;32m"
CLR_RED="\033[1;31m"

INSTALL_PREFIX="${HOME}/.local"

echo -e "${CLR_BOLD}🗑️ Desinstalando EBSV...${CLR_RESET}"

rm -f "${INSTALL_PREFIX}/bin/ebsv"
rm -rf "${INSTALL_PREFIX}/share/ebsv"
rm -f "${INSTALL_PREFIX}/share/applications/ebsv.desktop"
rm -f "${INSTALL_PREFIX}/share/icons/hicolor/scalable/apps/ebsv.svg"
rm -f "${INSTALL_PREFIX}/share/icons/hicolor/256x256/apps/ebsv.png"

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "${INSTALL_PREFIX}/share/applications" >/dev/null 2>&1 || true
fi

echo -e "${CLR_GREEN}✓ EBSV ha sido desinstalado correctamente de ${INSTALL_PREFIX}.${CLR_RESET}"

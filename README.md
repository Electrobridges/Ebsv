<div align="center">

# EBSV (ElectroBridges Solution Visor)

**Visor de imágenes ultrarrápido, minimalista y acelerado por GPU desarrollado por Daniel Puentes (ElectroBridges) para Arch Linux y entornos Wayland (Hyprland).**

[![CI](https://github.com/Electrobridges/Ebsv/actions/workflows/ci.yml/badge.svg)](https://github.com/Electrobridges/Ebsv/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://opensource.org/licenses/MIT)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-brightgreen.svg)](https://www.python.org/)
[![Wayland Ready](https://img.shields.io/badge/Wayland-Native-cyan.svg)](https://wayland.freedesktop.org/)
[![Arch Linux](https://img.shields.io/badge/Arch%20Linux-Hyprland-1793d1.svg)](https://archlinux.org/)

</div>

---

## Capturas de Pantalla

<!-- Puedes colocar tus capturas en docs/screenshots/ y enlazarlas aquí -->
<div align="center">
  <img src="docs/screenshots/preview.png" alt="EBSV Preview" width="850"/>
</div>

---

## Características Principales

* **Ultra Rápido y Acelerado por GPU**: Renderizado fluido a 60/120+ FPS mediante `QGraphicsView` con backend OpenGL.
* **Navegación Intuitiva**: Ordenación natural de archivos (`img1`, `img2`, `img10`) y precarga multihilo en segundo plano para transiciones instantáneas.
* **Zoom Inteligente al Cursor**: Zoom suave centrado en la posición exacta del cursor con rueda o teclado.
* **Barra de Menú Moderna (Tema Oscuro Nord)**: Acceso rápido a todas las opciones (`Ctrl+M` para mostrar/ocultar).
* **Transformaciones al Vuelo**: Rotación en 90° (`r`/`R`), espejo horizontal (`m`) y volteo vertical (`v`).
* **Soporte de Animaciones**: Reproducción y pausa de GIFs animados y WebP con la barra espaciadora (`Espacio` / `p`).
* **Integración Wayland**: Copia instantánea al portapapeles nativo con `wl-copy` / Qt (`y` o `Ctrl+C`).
* **Gestión de Archivos**: Eliminación segura / envío a la papelera con `d` o `Supr`.
* **HUD Minimalista**: Overlay discreto con información de archivo, índice, resolución, tamaño y nivel de zoom (`i`).
* **Integración con Hyprland**: Reglas de ventana flotante centrada preconfiguradas.

---

## Tabla de Atajos de Teclado y Ratón

| Categoría | Acción | Atajos |
| :--- | :--- | :--- |
| **Navegación** | Siguiente imagen | `l`, `→`, `j`, `↓`, `PageDown` |
| | Imagen anterior | `h`, `←`, `k`, `↑`, `PageUp`, `Backspace` |
| | Primera / Última imagen | `g` / `Home` (primera), `G` / `End` (última) |
| | Presentación (Slideshow) | `F5` |
| **Zoom y Vista** | Zoom In / Out | `+` / `-`, `Rueda del ratón`, `Ctrl + Rueda` |
| | Ajustar a ventana | `0`, `w` |
| | Tamaño original (100% 1:1)| `1` |
| | Arrastrar imagen (Pan) | Clic izquierdo o central sostenido y arrastrar |
| | Pantalla completa | `f`, `F11` |
| | Mostrar / Ocultar HUD | `i` |
| | Mostrar / Ocultar Menú | `Ctrl + M` |
| **Transformaciones** | Rotar 90° horario / antihorario | `r` / `R` (Shift+r) |
| | Espejo horizontal / vertical | `m` / `v` |
| | Pausar / Reanudar GIF | `p` o `Espacio` (en GIFs) |
| **Archivo y Sistema** | Abrir imagen / carpeta | `Ctrl + O` / `Ctrl + Shift + O` |
| | Guardar copia como... | `Ctrl + S` |
| | Copiar al portapapeles | `y`, `Ctrl + C` |
| | Mover a la papelera | `d`, `Delete` |
| | Ayuda (Lista de atajos) | `F1` o `?` |
| | Salir | `q`, `Escape`, `Ctrl + Q` |

---

## Instalación

### Método 1: Instalador Rápido (Recomendado)

Clona el repositorio y ejecuta el script de instalación automática:

```bash
git clone https://github.com/Electrobridges/Ebsv.git
cd ebsv
./install.sh
```

El script se encarga de:
1. Crear un entorno virtual aislado en `~/.local/share/ebsv/venv`.
2. Instalar el ejecutable en `~/.local/bin/ebsv`.
3. Registrar el icono oficial y el archivo de escritorio `ebsv.desktop`.

> **Nota:** Asegúrate de tener `~/.local/bin` en tu variable `$PATH`.

---

### Método 2: Arch Linux (PKGBUILD)

```bash
git clone https://github.com/Electrobridges/Ebsv.git
cd ebsv
makepkg -si
```

---

### Método 3: Con `pipx` o `pip`

```bash
# Con pipx (entorno aislado)
pipx install .

# O con pip
pip install .
```

---

## Integración con Arch Linux y Hyprland

### 1. Establecer EBSV como visor de imágenes predeterminado

```bash
xdg-mime default ebsv.desktop image/png image/jpeg image/webp image/gif image/bmp image/svg+xml image/tiff
```

### 2. Reglas recomendadas para `hyprland.conf`

Añade las siguientes líneas a tu `~/.config/hypr/hyprland.conf`:

```ini
# Ventana flotante, centrada y con tamaño ideal para EBSV
windowrulev2 = float, class:^(ebsv)$
windowrulev2 = center, class:^(ebsv)$
windowrulev2 = size 1100 750, class:^(ebsv)$
```

---

## Modo de Uso

```bash
# Abrir una imagen específica
ebsv /ruta/a/la/imagen.png

# Abrir todas las imágenes de un directorio
ebsv ~/Pictures/Screenshots/

# Abrir en modo pantalla completa
ebsv -f /ruta/a/la/imagen.png

# Iniciar presentación automática cambiando de foto cada 3 segundos
ebsv -s 3 ~/Pictures/Wallpapers/

# Desactivar aceleración OpenGL si se requiere renderizado por software
ebsv --no-gpu /ruta/a/imagen.png
```

---

## Desinstalación

Para desinstalar EBSV limpiamente de tu sistema:

```bash
./uninstall.sh
```

---

## Pruebas Automatizadas

Para ejecutar la suite de pruebas unitarias:

```bash
# Instalar dependencias de test
pip install -e ".[dev]"

# Ejecutar pytest
pytest -v
```

---

## Licencia

Este proyecto está bajo la licencia [MIT](LICENSE) © 2026 **Daniel Puentes (ElectroBridges)**.

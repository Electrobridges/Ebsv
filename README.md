# 🖼️ EBSV (Easy & Blazing Simple Viewer)

**EBSV** es un visor de imágenes ultrarrápido, minimalista y ligero diseñado específicamente para **Arch Linux** y entornos Wayland (**Hyprland**).

Construido con **Python + PyQt6** y aceleración por GPU (OpenGL viewport), ofrece una experiencia fluida sin latencia para navegación, zoom a la posición del cursor, soporte para GIFs/animaciones y control mediante atajos estilo Vim.

---

## ✨ Características Principales

* ⚡ **Inicio Instantáneo y Aceleración por GPU**: Renderizado mediante `QGraphicsView` con backend OpenGL.
* 🧭 **Navegación Fluida**: Ordenación natural de archivos (`img1`, `img2`, `img10`), precarga en segundo plano en hilos secundarios.
* 🔍 **Zoom Inteligente**: Zoom suave centrado en la posición exacta del cursor con rueda o teclado.
* 🔄 **Transformaciones al Vuelo**: Rotación en 90° (`r`/`R`), espejo horizontal (`m`) y vertical (`v`).
* 🎞️ **Soporte de Animaciones**: Reproducción y pausa de GIFs animados y WebP con la barra espaciadora (`Espacio` / `p`).
* 📋 **Integración Wayland**: Copia instantánea al portapapeles nativo con `wl-copy` / Qt (`y` o `Ctrl+C`).
* 🗑️ **Gestión de Archivos**: Eliminación / envío a la papelera seguro con `d` o `Supr`.
* 💡 **HUD Minimalista**: Overlay discreto con información de archivo, índice, resolución, tamaño y nivel de zoom (`i`).

---

## ⌨️ Tabla de Atajos de Teclado

| Acción | Atajos |
| :--- | :--- |
| **Siguiente imagen** | `l`, `→`, `j`, `↓`, `PageDown` |
| **Imagen anterior** | `h`, `←`, `k`, `↑`, `PageUp`, `Backspace` |
| **Primera / Última** | `g` / `Home` (primera), `G` / `End` (última) |
| **Zoom In / Out** | `+` / `-`, `Rueda del ratón` |
| **Ajustar a ventana** | `0`, `w` |
| **Escala 1:1 (100%)** | `1` |
| **Arrastrar (Pan)** | Clic izquierdo o central sostenido y arrastrar |
| **Rotar 90°** | `r` (Horario), `R` (Antihorario) |
| **Espejo / Volteo** | `m` (Horizontal), `v` (Vertical) |
| **Pausar / Reanudar GIF** | `p` o `Espacio` (si es GIF) |
| **Copiar al portapapeles**| `y`, `Ctrl + C` |
| **Mover a la papelera** | `d`, `Delete` |
| **Mostrar / Ocultar HUD**| `i` |
| **Mostrar / Ocultar Menú**| `Ctrl + M` |
| **Abrir imagen / carpeta**| `Ctrl + O` / `Ctrl + Shift + O` |
| **Guardar copia como...** | `Ctrl + S` |
| **Presentación (Slideshow)**| `F5` |
| **Ayuda (Atajos)** | `F1` o `?` |
| **Pantalla completa** | `f`, `F11` |
| **Salir** | `q`, `Escape`, `Ctrl + Q` |

---

## 🚀 Instalación y Uso

### 1. Dependencias y Entorno

Puedes instalar y ejecutar EBSV directamente usando `uv` o `pip`:

```bash
# Con uv (recomendado)
uv venv .venv
uv pip install -r requirements.txt

# O con python venv estándar
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Ejecutar

```bash
# Abrir una imagen
./ebsv /ruta/a/la/imagen.png

# Abrir el directorio actual
./ebsv

# Abrir en pantalla completa
./ebsv -f /ruta/a/la/imagen.png

# Modo presentación de diapositivas (cada 3 segundos)
./ebsv -s 3 /ruta/a/la/carpeta/
```

### 3. Integración en el Sistema (Arch Linux / Hyprland)

Para integrarlo en tu lanzador de aplicaciones (Rofi, Wofi, Walker, etc.) y como visor por defecto:

```bash
# Enlace simbólico del ejecutable en tu PATH
mkdir -p ~/.local/bin ~/.local/share/applications
ln -sf "$(pwd)/ebsv" ~/.local/bin/ebsv

# Copiar el archivo .desktop
cp ebsv.desktop ~/.local/share/applications/

# Actualizar base de datos MIME
update-desktop-database ~/.local/share/applications/

# Establecer como visor predeterminado para imágenes
xdg-mime default ebsv.desktop image/png image/jpeg image/webp image/gif image/bmp
```

### 4. Reglas recomendadas para Hyprland (`hyprland.conf`)

Agrega estas reglas en tu archivo `~/.config/hypr/hyprland.conf` para que EBSV se abra flotante, centrado y con un tamaño óptimo:

```ini
# Regla de ventana para EBSV
windowrulev2 = float, class:^(ebsv)$
windowrulev2 = center, class:^(ebsv)$
windowrulev2 = size 1100 750, class:^(ebsv)$
```

---

## 🧪 Pruebas Automatizadas

Para ejecutar la suite de pruebas:

```bash
PYTHONPATH=src .venv/bin/pytest -v
```

---

## 📄 Licencia

MIT

# 🖼️ EBSV - Plan de Desarrollo y Arquitectura

**EBSV** (*ElectroBridges Solution Visor*) es un visor de imágenes ligero, minimalista y ultra-rápido diseñado específicamente para un flujo de trabajo ágil en **Arch Linux + Hyprland (Wayland)** por **Daniel Puentes (ElectroBridges)**.

---

## 🎯 Objetivos del Proyecto

1. **Ligereza y Velocidad**: Inicio instantáneo, bajo consumo de recursos y aceleración por GPU.
2. **Minimalismo Estético**: Sin barras de herramientas pesadas por defecto; foco 100% en la imagen.
3. **Flujo de Trabajo Hyprland / Vim-friendly**: Control total mediante teclado (`h/j/k/l`, atajos rápidos) y ratón (zoom suave, arrastre).
4. **Integración con Wayland**: Soporte nativo de Wayland, portapapeles (`wl-copy`) y asociación MIME por defecto del sistema.

---

## 🛠️ Stack Tecnológico Propuesto

* **Lenguaje**: Python 3.12+ / 3.14+
* **Framework GUI**: **PyQt6** (usando `QGraphicsView` con backend OpenGL para zoom/pan a 60/120+ FPS sin lag).
* **Manejo de Imágenes**: `Pillow` (PIL) y soporte nativo de Qt (`QImageReader` para PNG, JPG, WebP, GIF, SVG, BMP, etc.).
* **Integración del Sistema**: Protocolo Wayland nativo (`QT_QPA_PLATFORM=wayland`), `wl-clipboard` y archivo `.desktop` estándar.

---

## 🗺️ Roadmap y Fases de Desarrollo

```mermaid
graph TD
    A[Fase 1: MVP Núcleo] --> B[Fase 2: UX e Interacción]
    B --> C[Fase 3: Integración con Hyprland y Sistema]
    C --> D[Fase 4: Optimizaciones y Galería]
```

---

### 📍 Fase 1: Núcleo MVP (Mínimo Producto Viable)
- [x] **Lector CLI**: Abrir imagen directamente pasando la ruta como argumento (`ebsv /ruta/imagen.png`).
- [x] **Exploración de Directorio**: Detectar automáticamente todas las imágenes del mismo directorio y ordenarlas de forma natural.
- [x] **Navegación**:
  - Siguiente / Anterior con flechas (`←` / `→`), teclas Vim (`h` / `l`, `j` / `k`), o botones de ratón.
  - Primera / Última imagen (`g` / `G`, `Home` / `End`).
- [x] **Zoom y Pan fluido**:
  - Zoom centrado en la posición del cursor con la rueda del ratón o teclas (`+` / `-`).
  - Arrastre de imagen (Pan) con clic izquierdo o central sostenido.
  - Atajos rápidos de ajuste: `0` / `w` (Ajustar a ventana) y `1` (Escala 1:1 original).
- [x] **Modos de Ventana**:
  - Pantalla completa con `f` o `F11`.
  - Salir rápido con `q` o `Escape`.

---

### 📍 Fase 2: Experiencia de Usuario y Herramientas (UX)
- [x] **Transformaciones**:
  - Rotar 90° en sentido horario (`r`) y antihorario (`R`).
  - Volteo horizontal (`m` / mirror) y vertical (`v`).
- [x] **Soporte de Animaciones**:
  - Reproducción de GIFs y WebP animados (`QMovie`).
  - Pausar / reanudar reproducción con `Espacio` o `p`.
- [x] **Overlay de Información (HUD)**:
  - Información discreta activable con `i`: Nombre de archivo, dimensiones (WxH), peso, índice (`5 / 42`) y nivel de zoom actual.
  - Notificaciones emergentes (Toasts) al ejecutar acciones (copia, rotación, zoom, etc.).
- [x] **Acciones de Archivo**:
  - Copiar imagen al portapapeles Wayland / Qt (`Ctrl+C` o `y`).
  - Eliminar imagen / mover a la papelera segura (`d` o `Supr`).
- [x] **Drag & Drop**:
  - Soporte para arrastrar imágenes desde el gestor de archivos directamente al visor.

---

### 📍 Fase 3: Integración con el Sistema y Hyprland
- [x] **Lanzador de Escritorio (`ebsv.desktop`)**:
  - Archivo `.desktop` estándar listo para instalar en `~/.local/share/applications/`.
- [x] **Asociación MIME**:
  - Definición completa de mimetypes para imágenes raster y vectoriales.
- [x] **Reglas de Hyprland**:
  - Documentadas en el README (`windowrulev2 = float, class:^(ebsv)$`).

---

### 📍 Fase 4: Optimizaciones y Características Avanzadas
- [x] **Caché y Pre-carga en Segundo Plano**:
  - Hilo secundario para precargar imágenes contiguas (buffer LRU en memoria), logrando transiciones instantáneas.
- [x] **Modo Slideshow / Presentación**:
  - Opción `-s / --slideshow <segundos>` vía CLI.
- [ ] **Modo Galería / Miniaturas**:
  - Barra de miniaturas inferior o vista cuadrícula desplegable con `Tab`.

---

## ⌨️ Esquema de Atajos de Teclado

| Acción | Atajos |
| :--- | :--- |
| **Siguiente imagen** | `l`, `→`, `j`, `↓`, `PageDown` |
| **Imagen anterior** | `h`, `←`, `k`, `↑`, `PageUp`, `Backspace` |
| **Primera / Última imagen** | `g` / `Home` (primera), `G` / `End` (última) |
| **Zoom In / Zoom Out** | `+` / `-`, `Rueda del ratón` |
| **Ajustar a ventana / 1:1** | `w` o `0` (Ajustar), `1` (100% 1:1) |
| **Rotar imagen** | `r` (90° der), `R` (90° izq) |
| **Espejo / Voltear** | `m` (Horizontal), `v` (Vertical) |
| **Pausar / Reanudar GIF** | `p` o `Espacio` (en GIFs) |
| **Pantalla completa** | `f`, `F11` |
| **Mostrar / Ocultar HUD** | `i` |
| **Copiar imagen al portapapeles** | `y`, `Ctrl + C` |
| **Mover a la papelera** | `d`, `Delete` |
| **Salir** | `q`, `Escape` |

---

## 📂 Estructura del Proyecto

```text
ebsv/
├── .gitignore
├── requirements.txt
├── ebsv.desktop
├── ebsv                  <- Script ejecutable principal
├── PLAN.md               <- Hoja de ruta y arquitectura
├── README.md             <- Documentación y guía de uso
├── src/
│   └── ebsv/
│       ├── __init__.py
│       ├── constants.py
│       ├── utils.py
│       ├── image_loader.py  <- Carga, prefetch y caché LRU
│       ├── viewer.py        <- QGraphicsView acelerado con OpenGL
│       ├── hud.py           <- Overlay HUD y toasts flotantes
│       ├── window.py        <- QMainWindow y atajos
│       └── cli.py           <- Parser de argumentos CLI
└── tests/
    ├── test_utils.py
    ├── test_viewer_and_loader.py
    ├── test_actions.py
    └── test_cli.py
```

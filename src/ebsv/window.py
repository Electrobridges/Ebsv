"""
Main Application Window for EBSV.
"""

from __future__ import annotations
import shutil
import subprocess
from pathlib import Path
from typing import List, Optional

from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtGui import QKeySequence, QShortcut, QDragEnterEvent, QDropEvent, QImage
from PyQt6.QtWidgets import (
    QMainWindow,
    QWidget,
    QStackedLayout,
    QApplication,
    QMessageBox,
)

try:
    import send2trash
    HAS_SEND2TRASH = True
except ImportError:
    HAS_SEND2TRASH = False

from ebsv.constants import APP_NAME, APP_TITLE, APP_ID, SUPPORTED_EXTENSIONS
from ebsv.image_loader import ImageLoader, ImageMetadata
from ebsv.viewer import ImageViewer
from ebsv.hud import HudOverlay, ToastNotification
from ebsv.utils import scan_images_in_directory, is_supported_image, natural_sort_key


class MainWindow(QMainWindow):
    """
    Main EBSV window integrating viewport, HUD, image navigation, shortcuts and Wayland clipboard.
    """

    def __init__(self, initial_path: Optional[Path] = None, enable_opengl: bool = True):
        super().__init__()

        self.setWindowTitle(APP_TITLE)
        self.resize(1000, 700)
        self.setMinimumSize(320, 240)
        self.setAcceptDrops(True)

        # Image state
        self.images: List[Path] = []
        self.current_index: int = -1
        self.current_meta: Optional[ImageMetadata] = None

        # Core components
        self.loader = ImageLoader(self)
        self.viewer = ImageViewer(self, enable_opengl=enable_opengl)

        # Overlays
        self.hud = HudOverlay(self)
        self.toast = ToastNotification(self)

        self._setup_layout()
        self._setup_connections()
        self._setup_shortcuts()

        if initial_path is not None:
            self.load_target(initial_path)

    def _setup_layout(self):
        # Set viewer as central widget
        self.setCentralWidget(self.viewer)

    def _setup_connections(self):
        self.viewer.zoom_changed.connect(self._on_zoom_changed)
        self.viewer.transform_changed.connect(self._on_transform_changed)

    def _setup_shortcuts(self):
        # Navigation shortcuts
        self._bind_keys(["l", "Right", "Page_Down", "j", "Down"], self.next_image)
        self._bind_keys(["h", "Left", "Page_Up", "k", "Up", "BackSpace"], self.prev_image)
        self._bind_keys(["g", "Home"], self.first_image)
        self._bind_keys(["G", "End"], self.last_image)

        # Zoom & Fit
        self._bind_keys(["+", "=", "Keypad_+"], lambda: self.viewer.zoom_in())
        self._bind_keys(["-", "_", "Keypad_-"], lambda: self.viewer.zoom_out())
        self._bind_keys(["0", "w"], self._fit_and_notify)
        self._bind_keys(["1"], self._actual_size_and_notify)

        # Transformations
        self._bind_keys(["r"], self.viewer.rotate_cw)
        self._bind_keys(["R"], self.viewer.rotate_ccw)
        self._bind_keys(["m"], self.viewer.flip_horizontal)
        self._bind_keys(["v"], self.viewer.flip_vertical)

        # HUD & Info
        self._bind_keys(["i"], self._toggle_hud)

        # Actions
        self._bind_keys(["y", "Ctrl+C"], self.copy_to_clipboard)
        self._bind_keys(["d", "Delete"], self.delete_current_image)
        self._bind_keys(["p"], self._toggle_animation)
        self._bind_keys(["Space"], self._on_space_pressed)

        # Window controls
        self._bind_keys(["f", "F11"], self.toggle_fullscreen)
        self._bind_keys(["q", "Escape"], self.close)

    def _bind_keys(self, keys: list[str], callback):
        for key in keys:
            sc = QShortcut(QKeySequence(key), self)
            sc.activated.connect(callback)

    def load_target(self, path: Path):
        """
        Loads a single image or scans a directory, setting current index accordingly.
        """
        path = path.resolve()
        if path.is_dir():
            self.images = scan_images_in_directory(path)
            if self.images:
                self.current_index = 0
                self._load_current()
            else:
                self.current_index = -1
                self.viewer.set_image(None)
                self.toast.show_message("No se encontraron imágenes en el directorio")
        elif path.is_file():
            parent_dir = path.parent
            self.images = scan_images_in_directory(parent_dir)
            try:
                self.current_index = self.images.index(path)
            except ValueError:
                self.images.append(path)
                self.images.sort(key=natural_sort_key)
                self.current_index = self.images.index(path)
            self._load_current()
        else:
            self.toast.show_message(f"Ruta no encontrada: {path.name}")

    def _load_current(self):
        if not self.images or self.current_index < 0 or self.current_index >= len(self.images):
            self.viewer.set_image(None)
            self.hud.hide()
            self.setWindowTitle(APP_TITLE)
            return

        current_path = self.images[self.current_index]
        pixmap, movie, meta = self.loader.load_image(current_path)
        self.current_meta = meta

        if meta.error:
            self.viewer.set_image(None)
            self.toast.show_message(f"⚠️ Error: {meta.error}", duration_ms=2500)
            self.setWindowTitle(f"Error - {current_path.name} - {APP_NAME}")
        else:
            self.viewer.set_image(pixmap, movie)
            self.setWindowTitle(f"{current_path.name} ({self.current_index + 1}/{len(self.images)}) - {APP_NAME}")

        self._update_hud_display()
        self.loader.prefetch_around(self.images, self.current_index)

    def _update_hud_display(self):
        if not self.images or self.current_index < 0:
            self.hud.hide()
            return

        current_path = self.images[self.current_index]
        total = len(self.images)
        idx_str = f"[{self.current_index + 1} / {total}]"
        
        dims = self.current_meta.dimensions_str if self.current_meta else ""
        size = self.current_meta.formatted_size if self.current_meta else ""

        zoom_pct = int(round(self.viewer._current_zoom * 100))
        zoom_str = f"{zoom_pct}% (Ajustado)" if self.viewer._fit_mode else f"{zoom_pct}%"

        parts = []
        if self.viewer._rotation_deg != 0:
            parts.append(f"⟳ {self.viewer._rotation_deg}°")
        if self.viewer._flip_h:
            parts.append("⇄")
        if self.viewer._flip_v:
            parts.append("⇅")
        if self.viewer.is_animated:
            parts.append("▶ GIF" if self.viewer.is_movie_running() else "⏸ GIF")

        transform_str = " ".join(parts)

        self.hud.update_info(
            index_str=idx_str,
            filename=current_path.name,
            dimensions=dims,
            size_str=size,
            zoom_str=zoom_str,
            transform_str=transform_str,
        )

    def _on_zoom_changed(self, zoom: float, is_fit: bool):
        self._update_hud_display()

    def _on_transform_changed(self, transform_desc: str):
        self._update_hud_display()

    def _fit_and_notify(self):
        self.viewer.fit_to_window()
        self.toast.show_message("Ajustado a ventana", duration_ms=1000)

    def _actual_size_and_notify(self):
        self.viewer.set_actual_size()
        self.toast.show_message("Escala 100% (1:1)", duration_ms=1000)

    def _toggle_hud(self):
        is_pinned = self.hud.toggle_pin()
        msg = "HUD: Activado" if is_pinned else "HUD: Auto-ocultar"
        self.toast.show_message(msg, duration_ms=1000)

    def _toggle_animation(self):
        if self.viewer.is_animated:
            running = self.viewer.toggle_movie_playback()
            self.toast.show_message("▶ Reproduciendo" if running else "⏸ Pausado", duration_ms=1000)
            self._update_hud_display()

    def _on_space_pressed(self):
        if self.viewer.is_animated:
            self._toggle_animation()
        else:
            self.next_image()

    def next_image(self):
        if not self.images:
            return
        self.current_index = (self.current_index + 1) % len(self.images)
        self._load_current()

    def prev_image(self):
        if not self.images:
            return
        self.current_index = (self.current_index - 1) % len(self.images)
        self._load_current()

    def first_image(self):
        if not self.images:
            return
        self.current_index = 0
        self._load_current()

    def last_image(self):
        if not self.images:
            return
        self.current_index = len(self.images) - 1
        self._load_current()

    def toggle_fullscreen(self):
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    def copy_to_clipboard(self):
        """
        Copies image to clipboard (Qt and Wayland wl-copy).
        """
        if not self.images or self.current_index < 0:
            return

        current_path = self.images[self.current_index]

        # 1. Qt Clipboard
        clipboard = QApplication.clipboard()
        qimg = QImage(str(current_path))
        if not qimg.isNull():
            clipboard.setImage(qimg)

        # 2. Wayland wl-copy for native Wayland apps
        if shutil.which("wl-copy"):
            try:
                # wl-copy with proper mimetype
                mime = "image/png"
                if current_path.suffix.lower() in (".jpg", ".jpeg"):
                    mime = "image/jpeg"
                elif current_path.suffix.lower() == ".webp":
                    mime = "image/webp"
                elif current_path.suffix.lower() == ".gif":
                    mime = "image/gif"
                subprocess.Popen(
                    ["wl-copy", "--type", mime],
                    stdin=open(current_path, "rb"),
                    stderr=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                )
            except Exception:
                pass

        self.toast.show_message("📋 Copiado al portapapeles")

    def delete_current_image(self):
        """
        Moves the current image to trash or deletes it.
        """
        if not self.images or self.current_index < 0:
            return

        target_path = self.images[self.current_index]
        try:
            if HAS_SEND2TRASH:
                send2trash.send2trash(str(target_path))
                self.toast.show_message("🗑️ Movido a la papelera")
            else:
                target_path.unlink()
                self.toast.show_message("🗑️ Archivo eliminado")

            self.loader.cache.remove(target_path)
            self.images.pop(self.current_index)

            if not self.images:
                self.current_index = -1
                self._load_current()
            else:
                if self.current_index >= len(self.images):
                    self.current_index = 0
                self._load_current()

        except Exception as e:
            self.toast.show_message(f"❌ Error al eliminar: {e}", duration_ms=2500)

    # --- Drag & Drop Support ---

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dropEvent(self, event: QDropEvent):
        urls = event.mimeData().urls()
        if urls:
            first_path = Path(urls[0].toLocalFile())
            if first_path.exists():
                self.load_target(first_path)
                event.acceptProposedAction()
                return
        super().dropEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._reposition_overlays()

    def _reposition_overlays(self):
        # HUD at top-left with padding
        self.hud.move(18, 18)

        # Toast notification centered near bottom
        tw = self.toast.width()
        th = self.toast.height()
        self.toast.move(
            int((self.width() - tw) / 2),
            int(self.height() - th - 24),
        )

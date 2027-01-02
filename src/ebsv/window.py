"""
Main Application Window for EBSV with responsive menu bar, viewport, HUD,
shortcuts and Wayland integration.
"""

from __future__ import annotations
import shutil
import subprocess
from pathlib import Path
from typing import List, Optional

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import (
    QKeySequence,
    QShortcut,
    QDragEnterEvent,
    QDropEvent,
    QImageReader,
    QAction,
    QIcon,
)
from PyQt6.QtWidgets import (
    QMainWindow,
    QWidget,
    QApplication,
    QFileDialog,
    QMenuBar,
    QMenu,
)

try:
    import send2trash
    HAS_SEND2TRASH = True
except ImportError:
    HAS_SEND2TRASH = False

from ebsv.constants import APP_NAME, APP_TITLE, APP_ID, SUPPORTED_EXTENSIONS, CLIPBOARD_MIME_TYPES
from ebsv.image_loader import ImageLoader, ImageMetadata
from ebsv.viewer import ImageViewer
from ebsv.hud import HudOverlay, ToastNotification
from ebsv.dialogs import ShortcutsDialog, AboutDialog
from ebsv.utils import (
    scan_images_in_directory,
    is_supported_image,
    natural_sort_key,
    get_image_filter_string,
    get_app_icon,
)


MENU_BAR_STYLESHEET = """
    QMenuBar {
        background-color: #16181e;
        color: #ECEFF4;
        font-family: system-ui, -apple-system, sans-serif;
        font-size: 13px;
        padding: 3px 6px;
        border-bottom: 1px solid rgba(255, 255, 255, 0.08);
    }
    QMenuBar::item {
        background-color: transparent;
        padding: 4px 10px;
        border-radius: 4px;
    }
    QMenuBar::item:selected {
        background-color: #2e3440;
        color: #88C0D0;
    }
    QMenuBar::item:pressed {
        background-color: #3b4252;
    }
    QMenu {
        background-color: #1c1f26;
        color: #ECEFF4;
        border: 1px solid rgba(255, 255, 255, 0.12);
        border-radius: 6px;
        padding: 5px 0px;
        font-family: system-ui, -apple-system, sans-serif;
        font-size: 13px;
    }
    QMenu::item {
        padding: 6px 26px 6px 20px;
        border-radius: 4px;
        margin: 2px 4px;
    }
    QMenu::item:selected {
        background-color: #3b4252;
        color: #88C0D0;
    }
    QMenu::separator {
        height: 1px;
        background-color: rgba(255, 255, 255, 0.1);
        margin: 4px 8px;
    }
    QMenu::icon {
        padding-left: 6px;
    }
"""


class MainWindow(QMainWindow):
    """
    Main EBSV window integrating viewport, menu bar, HUD, shortcuts and Wayland clipboard.
    """

    def __init__(self, initial_path: Optional[Path] = None, enable_opengl: bool = True):
        super().__init__()

        self.setWindowTitle(APP_TITLE)
        self.setWindowIcon(get_app_icon())
        self.resize(1000, 700)
        self.setMinimumSize(360, 260)
        self.setAcceptDrops(True)

        # Image state
        self.images: List[Path] = []
        self.current_index: int = -1
        self.current_meta: Optional[ImageMetadata] = None

        # Slideshow timer
        self._slideshow_timer: Optional[QTimer] = None
        self._was_menubar_visible_before_fullscreen: bool = True

        # Core components
        self.loader = ImageLoader(self)
        self.viewer = ImageViewer(self, enable_opengl=enable_opengl)

        # Overlays
        self.hud = HudOverlay(self)
        self.toast = ToastNotification(self)

        self._setup_layout()
        self._setup_menubar()
        self._setup_connections()
        self._setup_shortcuts()

        if initial_path is not None:
            self.load_target(initial_path)

    def _setup_layout(self):
        self.setCentralWidget(self.viewer)

    def _setup_menubar(self):
        menubar = self.menuBar()
        menubar.setStyleSheet(MENU_BAR_STYLESHEET)

        # ── 1. Menú Archivo ──────────────────────────────────────
        menu_file = menubar.addMenu("&Archivo")

        act_open_file = QAction("📂  Abrir imagen...", self)
        act_open_file.setShortcut(QKeySequence.StandardKey.Open)  # Ctrl+O
        act_open_file.triggered.connect(self.open_file_dialog)
        menu_file.addAction(act_open_file)

        act_open_folder = QAction("📁  Abrir carpeta...", self)
        act_open_folder.setShortcut(QKeySequence("Ctrl+Shift+O"))
        act_open_folder.triggered.connect(self.open_folder_dialog)
        menu_file.addAction(act_open_folder)

        act_save_as = QAction("💾  Guardar copia como...", self)
        # Ctrl+Shift+S is what the desktop convention gives for "Save as"; Ctrl+S
        # is what the README and the shortcuts dialog tell users to press.
        act_save_as.setShortcuts([QKeySequence.StandardKey.SaveAs, QKeySequence("Ctrl+S")])
        act_save_as.triggered.connect(self.save_file_as_dialog)
        menu_file.addAction(act_save_as)

        menu_file.addSeparator()

        act_copy = QAction("📋  Copiar al portapapeles", self)
        act_copy.setShortcut(QKeySequence.StandardKey.Copy)  # Ctrl+C
        act_copy.triggered.connect(self.copy_to_clipboard)
        menu_file.addAction(act_copy)

        act_delete = QAction("🗑️  Mover a la papelera", self)
        act_delete.setShortcut(QKeySequence.StandardKey.Delete)  # Delete
        act_delete.triggered.connect(self.delete_current_image)
        menu_file.addAction(act_delete)

        menu_file.addSeparator()

        act_exit = QAction("❌  Salir", self)
        act_exit.setShortcut(QKeySequence("Ctrl+Q"))
        act_exit.triggered.connect(self.close)
        menu_file.addAction(act_exit)

        # ── 2. Menú Ver ──────────────────────────────────────────
        menu_view = menubar.addMenu("&Ver")

        act_fullscreen = QAction("🔲  Pantalla completa", self)
        act_fullscreen.setShortcut(QKeySequence("F11"))
        act_fullscreen.triggered.connect(self.toggle_fullscreen)
        menu_view.addAction(act_fullscreen)

        menu_view.addSeparator()

        act_fit = QAction("📐  Ajustar a ventana", self)
        act_fit.setShortcut(QKeySequence("0"))
        act_fit.triggered.connect(self._fit_and_notify)
        menu_view.addAction(act_fit)

        act_actual_size = QAction("🔍  Tamaño original (100%)", self)
        act_actual_size.setShortcut(QKeySequence("1"))
        act_actual_size.triggered.connect(self._actual_size_and_notify)
        menu_view.addAction(act_actual_size)

        act_zoom_in = QAction("➕  Acercar (Zoom In)", self)
        act_zoom_in.setShortcut(QKeySequence("Ctrl+="))
        act_zoom_in.triggered.connect(lambda: self.viewer.zoom_in())
        menu_view.addAction(act_zoom_in)

        act_zoom_out = QAction("➖  Alejar (Zoom Out)", self)
        act_zoom_out.setShortcut(QKeySequence("Ctrl+-"))
        act_zoom_out.triggered.connect(lambda: self.viewer.zoom_out())
        menu_view.addAction(act_zoom_out)

        menu_view.addSeparator()

        act_toggle_hud = QAction("ℹ️  Mostrar / Ocultar HUD", self)
        act_toggle_hud.setShortcut(QKeySequence("i"))
        act_toggle_hud.triggered.connect(self._toggle_hud)
        menu_view.addAction(act_toggle_hud)

        act_toggle_menu = QAction("☰  Mostrar / Ocultar barra de menú", self)
        act_toggle_menu.setShortcut(QKeySequence("Ctrl+M"))
        act_toggle_menu.triggered.connect(self.toggle_menubar)
        menu_view.addAction(act_toggle_menu)

        # ── 3. Menú Imagen ───────────────────────────────────────
        menu_image = menubar.addMenu("&Imagen")

        act_rot_cw = QAction("↻  Rotar 90° en sentido horario", self)
        act_rot_cw.setShortcut(QKeySequence("r"))
        act_rot_cw.triggered.connect(self.viewer.rotate_cw)
        menu_image.addAction(act_rot_cw)

        act_rot_ccw = QAction("↺  Rotar 90° en sentido antihorario", self)
        # "r" and "R" are the same key for Qt (the case of a letter says nothing
        # about Shift), so both actions would register the same shortcut and
        # neither would fire: Qt reports an ambiguous overload and does nothing.
        act_rot_ccw.setShortcut(QKeySequence("Shift+R"))
        act_rot_ccw.triggered.connect(self.viewer.rotate_ccw)
        menu_image.addAction(act_rot_ccw)

        act_flip_h = QAction("⇄  Volteo horizontal (Espejo)", self)
        act_flip_h.setShortcut(QKeySequence("m"))
        act_flip_h.triggered.connect(self.viewer.flip_horizontal)
        menu_image.addAction(act_flip_h)

        act_flip_v = QAction("⇅  Volteo vertical", self)
        act_flip_v.setShortcut(QKeySequence("v"))
        act_flip_v.triggered.connect(self.viewer.flip_vertical)
        menu_image.addAction(act_flip_v)

        act_reset_trans = QAction("🔄  Restablecer orientación", self)
        act_reset_trans.triggered.connect(self.viewer.reset_transforms)
        menu_image.addAction(act_reset_trans)

        menu_image.addSeparator()

        act_toggle_anim = QAction("⏯️  Pausar / Reanudar animación", self)
        act_toggle_anim.setShortcut(QKeySequence("p"))
        act_toggle_anim.triggered.connect(self._toggle_animation)
        menu_image.addAction(act_toggle_anim)

        # ── 4. Menú Navegación ───────────────────────────────────
        menu_nav = menubar.addMenu("&Navegación")

        act_next = QAction("➡️  Siguiente imagen", self)
        act_next.setShortcut(QKeySequence("Right"))
        act_next.triggered.connect(self.next_image)
        menu_nav.addAction(act_next)

        act_prev = QAction("⬅️  Imagen anterior", self)
        act_prev.setShortcut(QKeySequence("Left"))
        act_prev.triggered.connect(self.prev_image)
        menu_nav.addAction(act_prev)

        act_first = QAction("⏮️  Primera imagen", self)
        act_first.setShortcut(QKeySequence("Home"))
        act_first.triggered.connect(self.first_image)
        menu_nav.addAction(act_first)

        act_last = QAction("⏭️  Última imagen", self)
        act_last.setShortcut(QKeySequence("End"))
        act_last.triggered.connect(self.last_image)
        menu_nav.addAction(act_last)

        menu_nav.addSeparator()

        act_slideshow = QAction("⏱️  Iniciar / Detener presentación", self)
        act_slideshow.setShortcut(QKeySequence("F5"))
        act_slideshow.triggered.connect(self.toggle_slideshow)
        menu_nav.addAction(act_slideshow)

        # ── 5. Menú Ayuda ────────────────────────────────────────
        menu_help = menubar.addMenu("A&yuda")

        act_shortcuts = QAction("⌨️  Atajos de teclado...", self)
        act_shortcuts.setShortcut(QKeySequence("F1"))
        act_shortcuts.triggered.connect(self.show_shortcuts_dialog)
        menu_help.addAction(act_shortcuts)

        menu_help.addSeparator()

        act_about = QAction("ℹ️  Acerca de EBSV...", self)
        act_about.triggered.connect(self.show_about_dialog)
        menu_help.addAction(act_about)

    def _setup_connections(self):
        self.viewer.zoom_changed.connect(self._on_zoom_changed)
        self.viewer.transform_changed.connect(self._on_transform_changed)
        # The toast grows or shrinks with the text, so it has to be placed again.
        self.toast.message_shown.connect(self._reposition_overlays)

    def _setup_shortcuts(self):
        # Vim & extra navigation shortcuts
        self._bind_keys(["l", "PgDown", "j", "Down"], self.next_image)
        self._bind_keys(["h", "PgUp", "k", "Up", "BackSpace"], self.prev_image)
        self._bind_keys(["g"], self.first_image)
        # Same as with the rotate actions: "G" alone is the "g" key.
        self._bind_keys(["Shift+G"], self.last_image)

        # Zoom & Fit shortcuts
        # The numeric keypad is covered by "+" and "-": Qt retries a match
        # ignoring the keypad modifier.
        self._bind_keys(["+", "="], lambda: self.viewer.zoom_in())
        self._bind_keys(["-", "_"], lambda: self.viewer.zoom_out())
        self._bind_keys(["w"], self._fit_and_notify)

        # Actions & Shortcuts
        self._bind_keys(["y"], self.copy_to_clipboard)
        self._bind_keys(["d"], self.delete_current_image)
        self._bind_keys(["Space"], self._on_space_pressed)
        self._bind_keys(["f"], self.toggle_fullscreen)
        self._bind_keys(["q", "Escape"], self.close)
        self._bind_keys(["?"], self.show_shortcuts_dialog)

    def _bind_keys(self, keys: list[str], callback):
        for key in keys:
            sc = QShortcut(QKeySequence(key), self)
            sc.activated.connect(callback)

    # --- Dialog & Menu Actions ---

    def open_file_dialog(self):
        """
        Open a file chooser dialog to pick a single image.
        """
        start_dir = (
            str(self.images[self.current_index].parent)
            if self.images and 0 <= self.current_index < len(self.images)
            else str(Path.home())
        )
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Abrir imagen",
            start_dir,
            get_image_filter_string(),
        )
        if file_path:
            self.load_target(Path(file_path))

    def open_folder_dialog(self):
        """
        Open a folder chooser dialog to browse all images in a directory.
        """
        start_dir = (
            str(self.images[self.current_index].parent)
            if self.images and 0 <= self.current_index < len(self.images)
            else str(Path.home())
        )
        dir_path = QFileDialog.getExistingDirectory(
            self,
            "Abrir carpeta con imágenes",
            start_dir,
        )
        if dir_path:
            self.load_target(Path(dir_path))

    def save_file_as_dialog(self):
        """
        Save/export a copy of the current image to a new location.
        """
        if not self.images or self.current_index < 0:
            self.toast.show_message("No hay ninguna imagen cargada")
            return

        current_path = self.images[self.current_index]
        suggested_name = f"copia_{current_path.name}"
        dialog = QFileDialog(
            self,
            "Guardar imagen como...",
            str(current_path.parent),
            get_image_filter_string(),
        )
        dialog.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
        dialog.selectFile(suggested_name)
        # The copy keeps the bytes of the original, so a name typed without an
        # extension gets the original's. Without this the copy is saved without
        # one and the folder scan does not list it. Qt asks before replacing a
        # file that already has the final name.
        dialog.setDefaultSuffix(current_path.suffix.lstrip("."))
        if not dialog.exec() or not dialog.selectedFiles():
            return

        save_path = dialog.selectedFiles()[0]
        try:
            shutil.copy2(current_path, save_path)
            self.toast.show_message(f"💾 Guardado: {Path(save_path).name}")
        except Exception as e:
            self.toast.show_message(f"❌ Error al guardar: {e}", duration_ms=2500)

    def toggle_menubar(self):
        """
        Toggle menubar visibility (accessible via Ctrl+M).
        """
        is_visible = self.menuBar().isVisible()
        self.menuBar().setVisible(not is_visible)
        msg = "Menú: Oculto (Ctrl+M para mostrar)" if is_visible else "Menú: Visible"
        self.toast.show_message(msg, duration_ms=1200)

    def start_slideshow(self, seconds: Optional[float] = None):
        """
        Starts the slideshow playback, without notification.

        `seconds` sets the interval. Without it, the interval of a previous
        slideshow is kept (3 seconds the first time).
        """
        if self._slideshow_timer is None:
            self._slideshow_timer = QTimer(self)
            self._slideshow_timer.setInterval(3000)
            self._slideshow_timer.timeout.connect(self.next_image)
        if seconds is not None:
            self._slideshow_timer.setInterval(int(seconds * 1000))
        self._slideshow_timer.start()

    def toggle_slideshow(self):
        """
        Start or stop automated slideshow playback.
        """
        if self._slideshow_timer and self._slideshow_timer.isActive():
            self._slideshow_timer.stop()
            self.toast.show_message("⏱️ Presentación detenida", duration_ms=1200)
        else:
            self.start_slideshow()
            seconds = self._slideshow_timer.interval() / 1000
            self.toast.show_message(f"⏱️ Presentación iniciada ({seconds:g}s)", duration_ms=1200)

    def show_shortcuts_dialog(self):
        """
        Display full keyboard shortcuts modal.
        """
        dlg = ShortcutsDialog(self)
        dlg.exec()

    def show_about_dialog(self):
        """
        Display about EBSV modal.
        """
        dlg = AboutDialog(self)
        dlg.exec()

    # --- Loading & Navigation ---

    def load_target(self, path: Path):
        """
        Loads a single image or scans a directory, setting current index accordingly.
        """
        path = path.resolve()
        try:
            is_dir = path.is_dir()
            is_file = path.is_file()
        except OSError as e:
            # A parent directory without search permission makes stat() fail,
            # and is_dir()/is_file() raise instead of answering False.
            self.toast.show_message(f"❌ No se pudo acceder a la ruta: {e}", duration_ms=2500)
            return

        if is_dir:
            try:
                self.images = scan_images_in_directory(path)
            except OSError as e:
                # An unreadable directory is not an empty one.
                self.images = []
                self.current_index = -1
                self._load_current()
                self.toast.show_message(f"❌ No se pudo leer el directorio: {e}", duration_ms=2500)
                return
            if self.images:
                self.current_index = 0
                self._load_current()
            else:
                self.current_index = -1
                # Same cleanup as when the last image is deleted: clear the
                # viewer, hide the HUD and reset the title.
                self._load_current()
                self.toast.show_message("No se encontraron imágenes en el directorio")
        elif is_file:
            parent_dir = path.parent
            try:
                self.images = scan_images_in_directory(parent_dir)
            except OSError:
                # Without read access to the folder only the chosen image is listed.
                self.images = []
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
            self.menuBar().setVisible(self._was_menubar_visible_before_fullscreen)
        else:
            self._was_menubar_visible_before_fullscreen = self.menuBar().isVisible()
            self.menuBar().setVisible(False)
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
        # The viewer applies the EXIF orientation (QImageReader.setAutoTransform),
        # but QImage(path) does not, so copying would hand over the image
        # sideways. Read it the same way the viewer does.
        reader = QImageReader(str(current_path))
        reader.setAutoTransform(True)
        qimg = reader.read()
        if qimg.isNull():
            # Qt cannot decode every format the viewer supports (it falls back
            # to Pillow), so ask the loader for the image that is on screen.
            pixmap, _movie, _meta = self.loader.load_image(current_path)
            if pixmap is not None:
                qimg = pixmap.toImage()
        copied = not qimg.isNull()
        if copied:
            clipboard.setImage(qimg)

        # 2. Wayland wl-copy for native Wayland apps
        # wl-copy passes the raw file bytes through, so it can only be used when
        # the MIME type matches the file content; otherwise the receiving app
        # would get, for example, BMP data labelled as image/png.
        mime = CLIPBOARD_MIME_TYPES.get(current_path.suffix.lower())
        if mime and shutil.which("wl-copy"):
            try:
                subprocess.Popen(
                    ["wl-copy", "--type", mime],
                    stdin=open(current_path, "rb"),
                    stderr=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                )
                copied = True
            except Exception:
                pass

        # Getting here means the file can no longer be decoded (or was removed
        # after it was shown) and wl-copy was unavailable or failed.
        if copied:
            self.toast.show_message("📋 Copiado al portapapeles")
        else:
            self.toast.show_message("❌ No se pudo copiar la imagen", duration_ms=2500)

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
        # toLocalFile() returns an empty string for URLs that are not local files;
        # Path("") would resolve to the current working directory.
        local_file = urls[0].toLocalFile() if urls else ""
        if local_file:
            first_path = Path(local_file)
            try:
                exists = first_path.exists()
            except OSError:
                # A parent directory without search permission makes stat() fail,
                # and exists() raises instead of answering False (Python 3.10-3.13).
                # The drop is ignored, as with a file that is not there.
                exists = False
            if exists:
                self.load_target(first_path)
                event.acceptProposedAction()
                return
        super().dropEvent(event)

    def closeEvent(self, event):
        # The executor threads are not daemons, so every prefetch still queued
        # would keep the process alive after the window is closed.
        self.loader.shutdown()
        super().closeEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._reposition_overlays()

    def _reposition_overlays(self):
        # Position HUD below menubar if menubar is visible
        hud_y = self.menuBar().height() + 14 if self.menuBar().isVisible() else 18
        self.hud.move(18, hud_y)

        # Toast notification centered near bottom
        tw = self.toast.width()
        th = self.toast.height()
        self.toast.move(
            int((self.width() - tw) / 2),
            int(self.height() - th - 24),
        )

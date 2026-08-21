"""
High-performance QGraphicsView image canvas with OpenGL acceleration,
smooth zoom-to-cursor, panning, and transformations.
"""

from __future__ import annotations
import math
from typing import Optional

from PyQt6.QtCore import Qt, QPoint, QPointF, QRectF, pyqtSignal
from PyQt6.QtGui import (
    QColor,
    QPainter,
    QPixmap,
    QTransform,
    QMovie,
    QWheelEvent,
    QMouseEvent,
    QResizeEvent,
    QPaintEvent,
    QFont,
)
from PyQt6.QtWidgets import (
    QGraphicsView,
    QGraphicsScene,
    QGraphicsPixmapItem,
    QGraphicsItem,
)
try:
    from PyQt6.QtOpenGLWidgets import QOpenGLWidget
    HAS_OPENGL = True
except ImportError:
    HAS_OPENGL = False

from ebsv.constants import (
    BG_COLOR_HEX,
    ZOOM_FACTOR_IN,
    ZOOM_FACTOR_OUT,
    MIN_ZOOM_LEVEL,
    MAX_ZOOM_LEVEL,
)


class ImageViewer(QGraphicsView):
    """
    Hardware-accelerated viewport for viewing, panning, zooming, and transforming images.
    """

    zoom_changed = pyqtSignal(float, bool)  # (zoom_ratio, is_fit_mode)
    transform_changed = pyqtSignal(str)     # description of active transforms
    empty_state_clicked = pyqtSignal()

    def __init__(self, parent=None, enable_opengl: bool = True):
        super().__init__(parent)

        self._enable_opengl = enable_opengl and HAS_OPENGL
        self._setup_view()

        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)

        self._pixmap_item: Optional[QGraphicsPixmapItem] = None
        self._movie: Optional[QMovie] = None

        # Image state
        self._orig_width: int = 0
        self._orig_height: int = 0
        self._rotation_deg: int = 0
        self._flip_h: bool = False
        self._flip_v: bool = False

        # Zoom & pan state
        self._fit_mode: bool = True
        self._current_zoom: float = 1.0
        self._is_panning: bool = False
        self._pan_start_pos: QPoint = QPoint()

    def _setup_view(self):
        if self._enable_opengl:
            try:
                gl_widget = QOpenGLWidget()
                self.setViewport(gl_widget)
            except Exception:
                pass

        self.setBackgroundBrush(QColor(BG_COLOR_HEX))
        self.setRenderHints(
            QPainter.RenderHint.Antialiasing
            | QPainter.RenderHint.SmoothPixmapTransform
        )
        self.setOptimizationFlags(
            QGraphicsView.OptimizationFlag.DontAdjustForAntialiasing
            | QGraphicsView.OptimizationFlag.DontSavePainterState
        )
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setFrameShape(QGraphicsView.Shape.NoFrame)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.NoAnchor)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.NoAnchor)
        self.setMouseTracking(True)

    def set_image(self, pixmap: Optional[QPixmap], movie: Optional[QMovie] = None):
        """
        Sets a new static pixmap or animated movie to display.
        """
        # Stop previous movie if running
        if self._movie is not None:
            try:
                self._movie.stop()
                self._movie.frameChanged.disconnect(self._on_movie_frame_changed)
            except Exception:
                pass
            self._movie = None

        self._scene.clear()
        self._pixmap_item = None
        self._rotation_deg = 0
        self._flip_h = False
        self._flip_v = False
        self._fit_mode = True

        if movie is not None:
            self._movie = movie
            self._movie.frameChanged.connect(self._on_movie_frame_changed)
            self._movie.start()
            current_pix = self._movie.currentPixmap()
            if not current_pix.isNull():
                self._orig_width = current_pix.width()
                self._orig_height = current_pix.height()
                self._pixmap_item = self._scene.addPixmap(current_pix)
            else:
                self._orig_width = 100
                self._orig_height = 100
                self._pixmap_item = self._scene.addPixmap(QPixmap())
        elif pixmap is not None and not pixmap.isNull():
            self._orig_width = pixmap.width()
            self._orig_height = pixmap.height()
            self._pixmap_item = self._scene.addPixmap(pixmap)
        else:
            self._orig_width = 0
            self._orig_height = 0

        if self._pixmap_item is not None:
            self._pixmap_item.setTransformationMode(Qt.TransformationMode.SmoothTransformation)
            self._update_item_transform()
            self.fit_to_window()
        else:
            self._current_zoom = 1.0
            self.zoom_changed.emit(1.0, True)

        self._emit_transform_status()

    def _on_movie_frame_changed(self):
        if self._movie is not None and self._pixmap_item is not None:
            pix = self._movie.currentPixmap()
            if not pix.isNull():
                self._pixmap_item.setPixmap(pix)

    def toggle_movie_playback(self) -> bool:
        """
        Toggle play / pause for animated GIF/WebP.
        Returns True if running, False if paused or not animated.
        """
        if self._movie is not None:
            if self._movie.state() == QMovie.MovieState.Running:
                self._movie.setPaused(True)
                return False
            else:
                self._movie.setPaused(False)
                return True
        return False

    def is_movie_running(self) -> bool:
        return self._movie is not None and self._movie.state() == QMovie.MovieState.Running

    @property
    def is_animated(self) -> bool:
        return self._movie is not None

    def _update_item_transform(self):
        if self._pixmap_item is None:
            return

        w = self._orig_width
        h = self._orig_height

        # Build transform centered on item center
        t = QTransform()
        t.translate(w / 2.0, h / 2.0)
        t.rotate(self._rotation_deg)
        t.scale(-1.0 if self._flip_h else 1.0, -1.0 if self._flip_v else 1.0)
        t.translate(-w / 2.0, -h / 2.0)

        self._pixmap_item.setTransform(t)
        self._scene.setSceneRect(self._pixmap_item.sceneBoundingRect())

    def get_effective_size(self) -> tuple[int, int]:
        if self._rotation_deg in (90, 270):
            return self._orig_height, self._orig_width
        return self._orig_width, self._orig_height

    def fit_to_window(self):
        """
        Fits image proportionally to the viewport and centers it.
        """
        if self._pixmap_item is None or self._orig_width == 0 or self._orig_height == 0:
            return

        self._fit_mode = True
        vw = max(10, self.viewport().width())
        vh = max(10, self.viewport().height())

        eff_w, eff_h = self.get_effective_size()

        scale_x = vw / eff_w
        scale_y = vh / eff_h
        scale = min(scale_x, scale_y)

        # Apply scale directly via QGraphicsView transform
        self.setTransform(QTransform().scale(scale, scale))
        self._current_zoom = scale

        # Center on scene
        scene_center = self._pixmap_item.sceneBoundingRect().center()
        self.centerOn(scene_center)

        self.zoom_changed.emit(self._current_zoom, True)

    def set_actual_size(self):
        """
        Sets zoom to 100% (1:1 native pixels).
        """
        if self._pixmap_item is None:
            return

        self._fit_mode = False
        self._current_zoom = 1.0
        self.setTransform(QTransform().scale(1.0, 1.0))
        scene_center = self._pixmap_item.sceneBoundingRect().center()
        self.centerOn(scene_center)
        self.zoom_changed.emit(1.0, False)

    def zoom_in(self, factor: float = ZOOM_FACTOR_IN, center_point: Optional[QPoint] = None):
        self._apply_zoom(factor, center_point)

    def zoom_out(self, factor: float = ZOOM_FACTOR_OUT, center_point: Optional[QPoint] = None):
        self._apply_zoom(factor, center_point)

    def _apply_zoom(self, factor: float, center_point: Optional[QPoint] = None):
        if self._pixmap_item is None:
            return

        new_zoom = self._current_zoom * factor
        if new_zoom < MIN_ZOOM_LEVEL or new_zoom > MAX_ZOOM_LEVEL:
            return

        self._fit_mode = False

        if center_point is None:
            center_point = self.viewport().rect().center()

        # Anchor at mouse point in scene coordinates
        old_scene_pos = self.mapToScene(center_point)

        self._current_zoom = new_zoom
        self.scale(factor, factor)

        new_scene_pos = self.mapToScene(center_point)
        delta = new_scene_pos - old_scene_pos

        self.translate(delta.x(), delta.y())
        self.zoom_changed.emit(self._current_zoom, False)

    def rotate_cw(self):
        """Rotate 90 degrees clockwise."""
        self._rotation_deg = (self._rotation_deg + 90) % 360
        self._update_item_transform()
        if self._fit_mode:
            self.fit_to_window()
        self._emit_transform_status()

    def rotate_ccw(self):
        """Rotate 90 degrees counter-clockwise."""
        self._rotation_deg = (self._rotation_deg - 90) % 360
        self._update_item_transform()
        if self._fit_mode:
            self.fit_to_window()
        self._emit_transform_status()

    def flip_horizontal(self):
        """Mirror horizontally."""
        self._flip_h = not self._flip_h
        self._update_item_transform()
        self._emit_transform_status()

    def flip_vertical(self):
        """Flip vertically."""
        self._flip_v = not self._flip_v
        self._update_item_transform()
        self._emit_transform_status()

    def reset_transforms(self):
        self._rotation_deg = 0
        self._flip_h = False
        self._flip_v = False
        self._update_item_transform()
        self.fit_to_window()
        self._emit_transform_status()

    def _emit_transform_status(self):
        parts = []
        if self._rotation_deg != 0:
            parts.append(f"⟳ {self._rotation_deg}°")
        if self._flip_h:
            parts.append("⇄ Mirror")
        if self._flip_v:
            parts.append("⇅ Flip")
        self.transform_changed.emit("  ".join(parts))

    # --- Mouse & Interaction Events ---

    def wheelEvent(self, event: QWheelEvent):
        delta = event.angleDelta().y()
        if delta == 0:
            return

        factor = ZOOM_FACTOR_IN if delta > 0 else ZOOM_FACTOR_OUT
        self.zoom_in(factor, event.position().toPoint())
        event.accept()

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() in (Qt.MouseButton.LeftButton, Qt.MouseButton.MiddleButton):
            self._is_panning = True
            self._pan_start_pos = event.pos()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        if self._is_panning:
            delta = event.pos() - self._pan_start_pos
            self._pan_start_pos = event.pos()
            # Pan view
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - delta.x())
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - delta.y())
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        if event.button() in (Qt.MouseButton.LeftButton, Qt.MouseButton.MiddleButton):
            self._is_panning = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
            event.accept()
        else:
            super().mouseReleaseEvent(event)

    def resizeEvent(self, event: QResizeEvent):
        super().resizeEvent(event)
        if self._fit_mode and self._pixmap_item is not None:
            self.fit_to_window()

    def paintEvent(self, event: QPaintEvent):
        super().paintEvent(event)
        # If no image loaded, paint clean placeholder text
        if self._pixmap_item is None or self._orig_width == 0:
            painter = QPainter(self.viewport())
            painter.setPen(QColor("#5E81AC"))
            font = QFont()
            font.setPointSize(14)
            font.setBold(True)
            painter.setFont(font)
            text = "EBSV\n\nArrastra imágenes aquí o abre desde terminal:\nebsv /ruta/a/imagen.png"
            painter.drawText(
                self.viewport().rect(),
                Qt.AlignmentFlag.AlignCenter,
                text,
            )

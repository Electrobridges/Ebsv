"""
HUD (Heads-Up Display) and toast notification overlays for EBSV.
"""

from __future__ import annotations
from typing import Optional

from PyQt6.QtCore import Qt, QTimer, QPropertyAnimation, QEasingCurve, pyqtSignal
from PyQt6.QtWidgets import (
    QWidget,
    QLabel,
    QHBoxLayout,
    QVBoxLayout,
    QGraphicsOpacityEffect,
)

from ebsv.constants import HUD_BG_COLOR, HUD_TEXT_COLOR, HUD_ACCENT_COLOR, HUD_BORDER_COLOR


class HudOverlay(QWidget):
    """
    Floating modern HUD overlay displaying image information, index, dimensions, and zoom level.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self._is_visible_pinned = True
        self._fade_timer = QTimer(self)
        self._fade_timer.setSingleShot(True)
        self._fade_timer.setInterval(3000)
        self._fade_timer.timeout.connect(self._auto_fade_out)

        self._opacity_effect = QGraphicsOpacityEffect(self)
        self._opacity_effect.setOpacity(1.0)
        self.setGraphicsEffect(self._opacity_effect)

        self._anim = QPropertyAnimation(self._opacity_effect, b"opacity")
        self._anim.setDuration(250)
        self._anim.setEasingCurve(QEasingCurve.Type.InOutQuad)

        self._setup_ui()

    def _setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 6, 12, 6)
        layout.setSpacing(12)

        self.setStyleSheet(f"""
            QWidget {{
                background-color: {HUD_BG_COLOR};
                color: {HUD_TEXT_COLOR};
                border-radius: 8px;
                border: 1px solid {HUD_BORDER_COLOR};
                font-family: system-ui, -apple-system, sans-serif;
                font-size: 13px;
            }}
        """)

        # Index label: [ 1 / 20 ]
        self.index_label = QLabel(self)
        self.index_label.setStyleSheet(f"color: {HUD_ACCENT_COLOR}; font-weight: bold;")
        layout.addWidget(self.index_label)

        # File name
        self.filename_label = QLabel(self)
        self.filename_label.setStyleSheet("font-weight: 600;")
        layout.addWidget(self.filename_label)

        # Details: 1920x1080 • 1.2 MB
        self.details_label = QLabel(self)
        self.details_label.setStyleSheet("color: rgba(236, 239, 244, 0.75);")
        layout.addWidget(self.details_label)

        # Zoom & Transformation status
        self.zoom_label = QLabel(self)
        self.zoom_label.setStyleSheet(f"color: {HUD_ACCENT_COLOR};")
        layout.addWidget(self.zoom_label)

        self.adjustSize()

    def update_info(
        self,
        index_str: str,
        filename: str,
        dimensions: str,
        size_str: str,
        zoom_str: str,
        transform_str: str = "",
    ):
        self.index_label.setText(index_str)
        self.filename_label.setText(filename)
        
        details = []
        if dimensions:
            details.append(dimensions)
        if size_str:
            details.append(size_str)
        self.details_label.setText("  •  ".join(details))

        zoom_text = zoom_str
        if transform_str:
            zoom_text += f"  [{transform_str}]"
        self.zoom_label.setText(zoom_text)

        self.adjustSize()
        self._trigger_display()

    def toggle_pin(self) -> bool:
        """
        Toggles permanent visibility mode.
        """
        self._is_visible_pinned = not self._is_visible_pinned
        if self._is_visible_pinned:
            self._fade_timer.stop()
            self._anim.stop()
            self._opacity_effect.setOpacity(1.0)
            self.show()
        else:
            self._fade_out()
        return self._is_visible_pinned

    def _trigger_display(self):
        self.show()
        self._anim.stop()
        self._opacity_effect.setOpacity(1.0)
        if not self._is_visible_pinned:
            self._fade_timer.start()

    def _auto_fade_out(self):
        if not self._is_visible_pinned:
            self._fade_out()

    def _fade_out(self):
        self._anim.stop()
        self._anim.setStartValue(self._opacity_effect.opacity())
        self._anim.setEndValue(0.0)
        self._anim.start()


class ToastNotification(QLabel):
    """
    Sleek toast notification bubble for brief user action feedback
    (e.g., 'Copiado al portapapeles', 'Rotado 90°').
    """

    # Emitted once the label has been resized to fit a new message, so the
    # parent can place it again (the width depends on the text).
    message_shown = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setStyleSheet(f"""
            QLabel {{
                background-color: {HUD_BG_COLOR};
                color: #A3BE8C;
                border-radius: 8px;
                border: 1px solid {HUD_BORDER_COLOR};
                font-family: system-ui, -apple-system, sans-serif;
                font-size: 13px;
                font-weight: bold;
                padding: 8px 16px;
            }}
        """)

        self._opacity_effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._opacity_effect)
        self._opacity_effect.setOpacity(0.0)

        self._anim = QPropertyAnimation(self._opacity_effect, b"opacity")
        self._anim.setDuration(200)
        # The fade-in and the fade-out share one animation, so both end with
        # `finished`; the label is only hidden when a fade-out is what ended.
        self._fading_out = False
        self._anim.finished.connect(self._on_anim_finished)

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self._fade_out)

        self.hide()

    def show_message(self, message: str, duration_ms: int = 1600):
        self.setText(message)
        self.adjustSize()
        self.message_shown.emit()
        self.show()
        self._fading_out = False
        self._hide_timer.stop()
        self._anim.stop()
        self._anim.setStartValue(self._opacity_effect.opacity())
        self._anim.setEndValue(1.0)
        self._anim.start()
        self._hide_timer.start(duration_ms)

    def _fade_out(self):
        self._fading_out = True
        self._anim.stop()
        self._anim.setStartValue(self._opacity_effect.opacity())
        self._anim.setEndValue(0.0)
        self._anim.start()

    def _on_anim_finished(self):
        if self._fading_out:
            self._fading_out = False
            self.hide()

"""
Dialogs for EBSV (Shortcuts help dialog and About dialog).
"""

from __future__ import annotations
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QWidget,
    QGridLayout,
    QFrame,
)

from ebsv import __version__, __app_name__
from ebsv.constants import HUD_BG_COLOR, HUD_TEXT_COLOR, HUD_ACCENT_COLOR, HUD_BORDER_COLOR


class ShortcutsDialog(QDialog):
    """
    Dialog displaying the full keyboard & mouse shortcuts reference.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Atajos de Teclado - EBSV")
        self.resize(560, 480)
        self.setMinimumSize(400, 350)
        self._setup_ui()

    def _setup_ui(self):
        self.setStyleSheet(f"""
            QDialog {{
                background-color: #181a20;
                color: {HUD_TEXT_COLOR};
                font-family: system-ui, -apple-system, sans-serif;
            }}
            QLabel {{
                color: {HUD_TEXT_COLOR};
            }}
            QPushButton {{
                background-color: #2e3440;
                color: #ECEFF4;
                border: 1px solid rgba(255, 255, 255, 0.15);
                border-radius: 6px;
                padding: 6px 18px;
                font-size: 13px;
                font-weight: 500;
            }}
            QPushButton:hover {{
                background-color: #3b4252;
                border-color: {HUD_ACCENT_COLOR};
            }}
            QPushButton:pressed {{
                background-color: #434c5e;
            }}
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 16)
        layout.setSpacing(14)

        # Title
        title_label = QLabel("⌨️ Atajos de Teclado y Ratón")
        title_label.setStyleSheet(f"font-size: 17px; font-weight: bold; color: {HUD_ACCENT_COLOR};")
        layout.addWidget(title_label)

        # Scroll area for shortcuts list
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("background: transparent;")

        content_widget = QWidget()
        grid = QGridLayout(content_widget)
        grid.setContentsMargins(4, 4, 4, 4)
        grid.setSpacing(10)

        categories = [
            (
                "🧭 Navegación",
                [
                    ("Siguiente imagen", "l  /  →  /  j  /  ↓  /  PageDown"),
                    ("Imagen anterior", "h  /  ←  /  k  /  ↑  /  PageUp  /  Backspace"),
                    ("Primera / Última imagen", "g  /  Home   •   G  /  End"),
                    ("Presentación (Slideshow)", "F5"),
                ],
            ),
            (
                "🔍 Zoom y Vista",
                [
                    ("Zoom In / Out", "+  /  -  •  Rueda del ratón"),
                    ("Ajustar a ventana", "0  /  w"),
                    ("Escala original 1:1 (100%)", "1"),
                    ("Arrastrar (Pan)", "Clic izquierdo o central sostenido"),
                    ("Pantalla completa", "f  /  F11"),
                    ("Mostrar / Ocultar HUD", "i"),
                    ("Mostrar / Ocultar Menú", "Ctrl + M"),
                ],
            ),
            (
                "🔄 Transformaciones y Animación",
                [
                    ("Rotar 90° horario / antihorario", "r   •   R (Shift+r)"),
                    ("Espejo horizontal / vertical", "m   •   v"),
                    ("Pausar / Reanudar GIF", "p  /  Espacio"),
                ],
            ),
            (
                "📁 Archivo y Acciones",
                [
                    ("Abrir archivo / carpeta", "Ctrl + O   •   Ctrl + Shift + O"),
                    ("Guardar imagen como...", "Ctrl + S"),
                    ("Copiar al portapapeles", "y  /  Ctrl + C"),
                    ("Mover a la papelera", "d  /  Delete"),
                    ("Cerrar / Salir", "q  /  Escape"),
                ],
            ),
        ]

        row = 0
        for cat_title, items in categories:
            cat_label = QLabel(cat_title)
            cat_label.setStyleSheet(f"font-size: 14px; font-weight: bold; color: {HUD_ACCENT_COLOR}; padding-top: 8px;")
            grid.addWidget(cat_label, row, 0, 1, 2)
            row += 1

            for action, key in items:
                lbl_action = QLabel(action)
                lbl_action.setStyleSheet("color: rgba(236, 239, 244, 0.85); font-size: 13px;")

                lbl_key = QLabel(key)
                lbl_key.setStyleSheet("""
                    background-color: rgba(255, 255, 255, 0.08);
                    color: #ECEFF4;
                    font-family: monospace;
                    font-size: 12px;
                    padding: 3px 8px;
                    border-radius: 4px;
                """)
                lbl_key.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

                grid.addWidget(lbl_action, row, 0)
                grid.addWidget(lbl_key, row, 1)
                row += 1

        scroll.setWidget(content_widget)
        layout.addWidget(scroll)

        # Close button
        btn_box = QHBoxLayout()
        btn_box.addStretch()
        btn_close = QPushButton("Entendido")
        btn_close.clicked.connect(self.accept)
        btn_box.addWidget(btn_close)
        layout.addLayout(btn_box)


class AboutDialog(QDialog):
    """
    Dialog displaying application information and license.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Acerca de EBSV")
        self.setFixedSize(440, 290)
        self._setup_ui()

    def _setup_ui(self):
        self.setStyleSheet(f"""
            QDialog {{
                background-color: #181a20;
                color: {HUD_TEXT_COLOR};
                font-family: system-ui, -apple-system, sans-serif;
            }}
            QLabel {{
                color: {HUD_TEXT_COLOR};
            }}
            QPushButton {{
                background-color: #2e3440;
                color: #ECEFF4;
                border: 1px solid rgba(255, 255, 255, 0.15);
                border-radius: 6px;
                padding: 6px 20px;
                font-size: 13px;
            }}
            QPushButton:hover {{
                background-color: #3b4252;
                border-color: {HUD_ACCENT_COLOR};
            }}
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 20)
        layout.setSpacing(12)

        # Title
        title_lbl = QLabel(f"🖼️ {__app_name__} <span style='font-size: 13px; color: {HUD_ACCENT_COLOR};'>v{__version__}</span>")
        title_lbl.setTextFormat(Qt.TextFormat.RichText)
        title_lbl.setStyleSheet("font-size: 20px; font-weight: bold;")
        layout.addWidget(title_lbl)

        # Subtitle
        desc_lbl = QLabel(
            "<b>ElectroBridges Solution Visor</b><br>"
            "Visor de imágenes ultrarrápido, minimalista y acelerado por GPU "
            "optimizado para Arch Linux y entornos Wayland (Hyprland).<br><br>"
            "Desarrollado por <b>Daniel Puentes</b> (<i>ElectroBridges</i>)."
        )
        desc_lbl.setTextFormat(Qt.TextFormat.RichText)
        desc_lbl.setWordWrap(True)
        desc_lbl.setStyleSheet("color: rgba(236, 239, 244, 0.85); font-size: 13px; line-height: 1.4;")
        layout.addWidget(desc_lbl)

        # Tech specs
        specs_lbl = QLabel(
            "• Backend: PyQt6 + OpenGL QGraphicsView<br>"
            "• Decodificador: QImageReader & Pillow (PIL)<br>"
            "• Portapapeles Wayland nativo (wl-clipboard)<br>"
            "• Licencia: MIT • Copyright © 2026 Daniel Puentes"
        )
        specs_lbl.setTextFormat(Qt.TextFormat.RichText)
        specs_lbl.setStyleSheet(f"color: {HUD_ACCENT_COLOR}; font-size: 12px; padding: 4px 0;")
        layout.addWidget(specs_lbl)

        layout.addStretch()

        # Close button
        btn_box = QHBoxLayout()
        btn_box.addStretch()
        btn_close = QPushButton("Cerrar")
        btn_close.clicked.connect(self.accept)
        btn_box.addWidget(btn_close)
        layout.addLayout(btn_box)

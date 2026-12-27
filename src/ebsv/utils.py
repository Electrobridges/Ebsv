"""
Utility functions for EBSV.
"""

from __future__ import annotations
import os
import re
from pathlib import Path
from typing import List, Union

from ebsv.constants import SUPPORTED_EXTENSIONS


def natural_sort_key(s: Union[str, Path]) -> list:
    """
    Sort key for natural alphanumeric sorting (e.g., 'img2' before 'img10').
    """
    text = str(s).lower()
    return [int(c) if c.isdigit() else c for c in re.split(r"(\d+)", text)]


def format_file_size(size_bytes: int) -> str:
    """
    Format a byte count into a human-readable string (B, KB, MB, GB).
    """
    if size_bytes < 1024:
        return f"{size_bytes} B"
    elif size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    elif size_bytes < 1024 * 1024 * 1024:
        return f"{size_bytes / (1024 * 1024):.2f} MB"
    else:
        return f"{size_bytes / (1024 * 1024 * 1024):.2f} GB"


def is_supported_image(path: Union[str, Path]) -> bool:
    """
    Check if a file has a supported image extension.
    """
    path_obj = Path(path)
    return path_obj.is_file() and path_obj.suffix.lower() in SUPPORTED_EXTENSIONS


def scan_images_in_directory(dir_path: Union[str, Path]) -> List[Path]:
    """
    Scan a directory for all supported image files, sorted naturally.

    Raises OSError (for example PermissionError) when the directory cannot be
    read, so that callers can tell an unreadable directory from an empty one.
    """
    p = Path(dir_path).resolve()
    if not p.is_dir():
        return []

    images = []
    with os.scandir(p) as it:
        for entry in it:
            if entry.is_file() and not entry.name.startswith("."):
                ext = os.path.splitext(entry.name)[1].lower()
                if ext in SUPPORTED_EXTENSIONS:
                    images.append(Path(entry.path))

    images.sort(key=natural_sort_key)
    return images


def get_image_filter_string() -> str:
    """
    Returns a filter string for QFileDialog with supported image formats.
    """
    all_patterns = " ".join(f"*{ext}" for ext in sorted(SUPPORTED_EXTENSIONS))
    return (
        f"Formatos de imagen soportados ({all_patterns});;"
        "PNG (*.png);;"
        "JPEG (*.jpg *.jpeg *.jpe *.jfif);;"
        "WebP (*.webp);;"
        "GIF (*.gif);;"
        "Bitmap (*.bmp *.dib);;"
        "SVG (*.svg *.svgz);;"
        "TIFF (*.tif *.tiff);;"
        "Todos los archivos (*.*)"
    )


def get_app_icon():
    """
    Returns the QIcon for EBSV, checking system theme and packaged assets.
    """
    from PyQt6.QtGui import QIcon

    # Try icon from theme
    icon = QIcon.fromTheme("ebsv")
    if not icon.isNull():
        return icon

    # Try packaged assets
    possible_paths = [
        Path(__file__).resolve().parent.parent.parent / "assets" / "ebsv.svg",
        Path(__file__).resolve().parent.parent.parent / "assets" / "ebsv.png",
        Path(__file__).resolve().parent / "assets" / "ebsv.svg",
        Path(__file__).resolve().parent / "assets" / "ebsv.png",
        Path("/usr/share/icons/hicolor/scalable/apps/ebsv.svg"),
        Path.home() / ".local/share/icons/hicolor/scalable/apps/ebsv.svg",
    ]
    for p in possible_paths:
        if p.is_file():
            return QIcon(str(p))

    return QIcon()


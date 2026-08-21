"""
Command-line interface and entrypoint for EBSV.
"""

from __future__ import annotations
import argparse
import os
import signal
import sys
from pathlib import Path

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication

from ebsv import __version__, __app_name__
from ebsv.constants import APP_TITLE, APP_ID
from ebsv.window import MainWindow
from ebsv.utils import get_app_icon


def parse_args(args=None):
    parser = argparse.ArgumentParser(
        prog="ebsv",
        description="EBSV - Easy & Blazing Simple Viewer: Fast, lightweight image viewer for Linux & Wayland.",
    )
    parser.add_argument(
        "path",
        nargs="?",
        default=None,
        help="Path to an image file or directory to open (defaults to current working directory).",
    )
    parser.add_argument(
        "-f",
        "--fullscreen",
        action="store_true",
        help="Start in fullscreen mode.",
    )
    parser.add_argument(
        "--no-gpu",
        action="store_true",
        help="Disable OpenGL acceleration and use software viewport rendering.",
    )
    parser.add_argument(
        "-s",
        "--slideshow",
        type=float,
        metavar="SECONDS",
        default=0.0,
        help="Automatically advance to the next image every SECONDS seconds.",
    )
    parser.add_argument(
        "-v",
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser.parse_args(args)


def main():
    # Allow clean exit with Ctrl+C
    signal.signal(signal.SIGINT, signal.SIG_DFL)

    # Wayland platform priority if not explicitly set
    if "QT_QPA_PLATFORM" not in os.environ:
        if os.environ.get("WAYLAND_DISPLAY") or os.environ.get("XDG_SESSION_TYPE") == "wayland":
            os.environ["QT_QPA_PLATFORM"] = "wayland;xcb"

    args = parse_args()

    # Determine target path
    target_path = None
    if args.path:
        target_path = Path(args.path).resolve()
    else:
        # Default to current directory if images exist, or none
        cwd = Path.cwd()
        target_path = cwd

    app = QApplication(sys.argv)
    app.setApplicationName(__app_name__)
    app.setApplicationDisplayName(APP_TITLE)
    app.setDesktopFileName(APP_ID)
    app.setWindowIcon(get_app_icon())

    window = MainWindow(initial_path=target_path, enable_opengl=not args.no_gpu)

    if args.fullscreen:
        window.showFullScreen()
    else:
        window.show()

    # Slideshow timer support
    if args.slideshow > 0:
        slideshow_timer = QTimer(window)
        slideshow_timer.setInterval(int(args.slideshow * 1000))
        slideshow_timer.timeout.connect(window.next_image)
        slideshow_timer.start()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()

"""
Command-line interface and entrypoint for EBSV.
"""

from __future__ import annotations
import argparse
import math
import os
import signal
import sys
from pathlib import Path

from PyQt6.QtWidgets import QApplication

from ebsv import __version__, __app_name__
from ebsv.constants import APP_TITLE, APP_ID
from ebsv.window import MainWindow
from ebsv.utils import get_app_icon


# QTimer intervals are whole milliseconds kept in a 32-bit signed integer.
_MIN_SLIDESHOW_SECONDS = 0.001
_MAX_SLIDESHOW_SECONDS = (2**31 - 1) / 1000


def _slideshow_seconds(value: str) -> float:
    """argparse type for --slideshow: a number of seconds QTimer can honour.

    Values <= 0 keep disabling the slideshow, as before.
    """
    try:
        seconds = float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"invalid float value: {value!r}") from exc
    if not math.isfinite(seconds) or seconds > _MAX_SLIDESHOW_SECONDS:
        raise argparse.ArgumentTypeError(
            f"must be a finite number of seconds, at most {_MAX_SLIDESHOW_SECONDS}"
        )
    if 0 < seconds < _MIN_SLIDESHOW_SECONDS:
        raise argparse.ArgumentTypeError(
            f"must be at least {_MIN_SLIDESHOW_SECONDS} seconds; "
            "a smaller interval makes the timer fire without pause"
        )
    return seconds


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
        type=_slideshow_seconds,
        metavar="SECONDS",
        default=0.0,
        help=(
            "Automatically advance to the next image every SECONDS seconds "
            f"(minimum {_MIN_SLIDESHOW_SECONDS})."
        ),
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

    window.show()
    if args.fullscreen:
        # showFullScreen() on its own leaves the menu bar on top of the image;
        # toggle_fullscreen() is what hides it. It has to run after show(), so
        # it sees the menu bar visible and restores it when fullscreen is left.
        window.toggle_fullscreen()

    # Slideshow timer support. The window owns the timer, so F5 toggles the
    # same slideshow this option starts.
    if args.slideshow > 0:
        window.start_slideshow(args.slideshow)

    sys.exit(app.exec())


if __name__ == "__main__":
    main()

"""
Constants and configuration defaults for EBSV.
"""

APP_NAME = "EBSV"
APP_TITLE = "EBSV - ElectroBridges Solution Visor"
APP_ID = "com.electrobridges.ebsv"

# Supported image extensions (lowercase)
SUPPORTED_EXTENSIONS = {
    # Standard raster formats
    ".png",
    ".jpg",
    ".jpeg",
    ".jpe",
    ".jfif",
    ".webp",
    ".bmp",
    ".dib",
    ".ico",
    ".icon",
    ".tif",
    ".tiff",
    ".pbm",
    ".pgm",
    ".ppm",
    ".pnm",
    ".xbm",
    ".xpm",
    ".tga",
    # Modern and animated formats
    ".gif",
    ".avif",
    ".heic",
    ".heif",
    ".jxl",
    # Vector formats
    ".svg",
    ".svgz",
}

ANIMATED_EXTENSIONS = {".gif", ".webp"}

# Extensions whose raw bytes can be handed to wl-copy with a matching MIME type.
# Anything else is left to the Qt clipboard, which offers the decoded image.
CLIPBOARD_MIME_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".jpe": "image/jpeg",
    ".jfif": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
}

# Zoom constants
ZOOM_FACTOR_IN = 1.20
ZOOM_FACTOR_OUT = 1.0 / 1.20
MIN_ZOOM_LEVEL = 0.02   # 2%
MAX_ZOOM_LEVEL = 50.0   # 5000%

# Colors / Styling
BG_COLOR_HEX = "#121317"
HUD_BG_COLOR = "rgba(18, 19, 23, 0.88)"
HUD_TEXT_COLOR = "#ECEFF4"
HUD_ACCENT_COLOR = "#88C0D0"
HUD_BORDER_COLOR = "rgba(255, 255, 255, 0.12)"

# Prefetch buffer size (number of images ahead and behind)
PREFETCH_AHEAD = 3
PREFETCH_BEHIND = 2

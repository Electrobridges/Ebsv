"""
Image loading, caching, and prefetching module for EBSV.
"""

from __future__ import annotations
import collections
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional, Tuple
from concurrent.futures import ThreadPoolExecutor

from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtGui import QImage, QImageReader, QPixmap, QMovie
from PIL import Image, ImageOps

from ebsv.constants import ANIMATED_EXTENSIONS, PREFETCH_AHEAD, PREFETCH_BEHIND
from ebsv.utils import format_file_size


@dataclass
class ImageMetadata:
    path: Path
    width: int = 0
    height: int = 0
    file_size: int = 0
    is_animated: bool = False
    error: Optional[str] = None

    @property
    def formatted_size(self) -> str:
        return format_file_size(self.file_size)

    @property
    def dimensions_str(self) -> str:
        if self.width > 0 and self.height > 0:
            return f"{self.width}×{self.height}"
        return "Unknown size"


class ImageCache:
    """
    In-memory LRU cache storing decoded QImage objects to avoid disk reads
    when navigating back and forth.
    """

    def __init__(self, capacity: int = 16):
        self.capacity = capacity
        self._cache: collections.OrderedDict[Path, Tuple[QImage, ImageMetadata]] = collections.OrderedDict()
        # The main thread and the prefetch threads share this cache. Without the
        # lock an eviction can land between the membership check and the lookup
        # in get(), and the KeyError aborts the app from a navigation slot.
        self._lock = threading.Lock()

    def get(self, path: Path) -> Optional[Tuple[QImage, ImageMetadata]]:
        with self._lock:
            if path in self._cache:
                self._cache.move_to_end(path)
                return self._cache[path]
            return None

    def put(self, path: Path, qimg: QImage, meta: ImageMetadata):
        with self._lock:
            if path in self._cache:
                self._cache.move_to_end(path)
            self._cache[path] = (qimg, meta)
            if len(self._cache) > self.capacity:
                self._cache.popitem(last=False)

    def remove(self, path: Path):
        with self._lock:
            self._cache.pop(path, None)

    def clear(self):
        with self._lock:
            self._cache.clear()


class ImageLoader(QObject):
    """
    Handles image decoding, animated GIF/WebP management, and background prefetching.
    """

    image_prefetched = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.cache = ImageCache(capacity=20)
        self._executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="ebsv_prefetch")
        # Paths queued or being decoded right now. The cache only tells what has
        # already been decoded, so without this set the same image is queued
        # again every time it falls in the prefetch window while it is still
        # being decoded, and the workers spend their time on copies.
        self._pending: set[Path] = set()
        self._pending_lock = threading.Lock()

    def load_image(self, path: Path) -> Tuple[Optional[QPixmap], Optional[QMovie], ImageMetadata]:
        """
        Loads an image synchronously for display. If animated, returns (None, QMovie, meta).
        If static, returns (QPixmap, None, meta).
        """
        path = path.resolve()
        try:
            file_size = path.stat().st_size
        except OSError:
            # exists() only suppresses some OSErrors before Python 3.14, so it
            # can raise from a navigation slot (the app aborts), and the file
            # can vanish between exists() and stat(). A missing size is not
            # worth an abort: the decoders below report the real problem.
            file_size = 0
        ext = path.suffix.lower()

        # Check for animated format
        if ext in ANIMATED_EXTENSIONS:
            try:
                movie = QMovie(str(path))
                if movie.isValid() and (movie.frameCount() > 1 or movie.frameCount() == -1 or ext == ".gif"):
                    movie.setCacheMode(QMovie.CacheMode.CacheAll)
                    movie.jumpToFrame(0)
                    first_pix = movie.currentPixmap()
                    w = first_pix.width() if not first_pix.isNull() else 0
                    h = first_pix.height() if not first_pix.isNull() else 0
                    meta = ImageMetadata(
                        path=path,
                        width=w,
                        height=h,
                        file_size=file_size,
                        is_animated=True,
                    )
                    return None, movie, meta
            except Exception:
                pass  # Fallback to static reader if movie fails

        # Check cache first
        cached = self.cache.get(path)
        if cached:
            qimg, meta = cached
            pixmap = QPixmap.fromImage(qimg)
            return pixmap, None, meta

        # Decode image using Qt QImageReader
        qimg, meta = self._decode_qimage(path, file_size)
        if qimg is not None and not qimg.isNull():
            self.cache.put(path, qimg, meta)
            pixmap = QPixmap.fromImage(qimg)
            return pixmap, None, meta

        # Fallback to Pillow if QImageReader fails (e.g. WebP/AVIF without Qt plugin, corrupted headers, etc.)
        qimg, meta = self._decode_pillow(path, file_size)
        if qimg is not None and not qimg.isNull():
            self.cache.put(path, qimg, meta)
            pixmap = QPixmap.fromImage(qimg)
            return pixmap, None, meta

        # Failed to load
        error_meta = ImageMetadata(
            path=path,
            file_size=file_size,
            error=meta.error or "No se pudo decodificar el formato de imagen.",
        )
        return None, None, error_meta

    def _decode_qimage(self, path: Path, file_size: int) -> Tuple[Optional[QImage], ImageMetadata]:
        try:
            reader = QImageReader(str(path))
            reader.setAutoTransform(True)
            qimg = reader.read()
            if not qimg.isNull():
                meta = ImageMetadata(
                    path=path,
                    width=qimg.width(),
                    height=qimg.height(),
                    file_size=file_size,
                    is_animated=False,
                )
                return qimg, meta
            return None, ImageMetadata(path=path, file_size=file_size, error=reader.errorString())
        except Exception as e:
            return None, ImageMetadata(path=path, file_size=file_size, error=str(e))

    def _decode_pillow(self, path: Path, file_size: int) -> Tuple[Optional[QImage], ImageMetadata]:
        try:
            with Image.open(path) as im:
                im = ImageOps.exif_transpose(im)
                w, h = im.size
                if im.mode != "RGBA":
                    im = im.convert("RGBA")
                data = im.tobytes("raw", "RGBA")
                qimg = QImage(data, w, h, QImage.Format.Format_RGBA8888).copy()
                meta = ImageMetadata(
                    path=path,
                    width=w,
                    height=h,
                    file_size=file_size,
                    is_animated=False,
                )
                return qimg, meta
        except Exception as e:
            return None, ImageMetadata(path=path, file_size=file_size, error=str(e))

    def prefetch_around(self, file_list: list[Path], current_idx: int):
        """
        Prefetch images before and after the current index in background threads.
        """
        if not file_list:
            return

        total = len(file_list)
        indices_to_prefetch = []

        for offset in range(1, PREFETCH_AHEAD + 1):
            idx = (current_idx + offset) % total
            indices_to_prefetch.append(idx)

        for offset in range(1, PREFETCH_BEHIND + 1):
            idx = (current_idx - offset) % total
            indices_to_prefetch.append(idx)

        for idx in indices_to_prefetch:
            # load_image() caches under the resolved path, so resolve here as well;
            # otherwise a symlinked image is prefetched under a key that load_image()
            # never looks up and gets decoded again when it is shown.
            path = file_list[idx].resolve()
            if path.suffix.lower() not in ANIMATED_EXTENSIONS and self.cache.get(path) is None:
                with self._pending_lock:
                    if path in self._pending:
                        continue
                    self._pending.add(path)
                self._executor.submit(self._prefetch_worker, path)

    def _prefetch_worker(self, path: Path):
        try:
            if not path.exists() or self.cache.get(path) is not None:
                return
            file_size = path.stat().st_size
            qimg, meta = self._decode_qimage(path, file_size)
            if qimg is None or qimg.isNull():
                qimg, meta = self._decode_pillow(path, file_size)
            if qimg is not None and not qimg.isNull():
                self.cache.put(path, qimg, meta)
                self.image_prefetched.emit(str(path))
        except Exception:
            pass
        finally:
            # The path can be queued again once the worker is done with it; a
            # failed decode leaves nothing in the cache to stop a retry.
            with self._pending_lock:
                self._pending.discard(path)

    def shutdown(self):
        # cancel_futures drops the prefetches that have not started yet; without
        # it the interpreter waits for the whole queue before exiting.
        self._executor.shutdown(wait=False, cancel_futures=True)

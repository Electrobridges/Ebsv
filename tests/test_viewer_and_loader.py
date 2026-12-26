import collections
import threading
import time

import pytest
from pathlib import Path
from PIL import Image, ImageDraw

from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QImage, QPixmap

from ebsv.image_loader import ImageCache, ImageLoader, ImageMetadata
from ebsv.viewer import ImageViewer
from ebsv.window import MainWindow


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


@pytest.fixture
def sample_images(tmp_path):
    # Image 1: 100x100 Red PNG
    img1_path = tmp_path / "img1.png"
    im1 = Image.new("RGB", (100, 100), color="red")
    im1.save(img1_path)

    # Image 2: 200x150 Blue JPEG
    img2_path = tmp_path / "img2.jpg"
    im2 = Image.new("RGB", (200, 150), color="blue")
    im2.save(img2_path)

    # Image 3: Animated GIF
    img3_path = tmp_path / "img3.gif"
    frame1 = Image.new("RGB", (50, 50), color="white")
    frame2 = Image.new("RGB", (50, 50), color="black")
    frame1.save(img3_path, save_all=True, append_images=[frame2], duration=100, loop=0)

    return [img1_path, img2_path, img3_path]


def test_image_loader_static(qapp, sample_images):
    loader = ImageLoader()
    pixmap, movie, meta = loader.load_image(sample_images[0])
    
    assert pixmap is not None
    assert not pixmap.isNull()
    assert movie is None
    assert meta.width == 100
    assert meta.height == 100
    assert meta.is_animated is False
    assert meta.error is None
    loader.shutdown()


def test_image_loader_animated(qapp, sample_images):
    loader = ImageLoader()
    pixmap, movie, meta = loader.load_image(sample_images[2])
    
    assert movie is not None
    assert meta.is_animated is True
    assert meta.width == 50
    assert meta.height == 50
    loader.shutdown()


def test_prefetch_caches_symlink_under_resolved_path(qapp, tmp_path):
    real = tmp_path / "real.png"
    Image.new("RGB", (20, 20), color="green").save(real)
    link = tmp_path / "link.png"
    link.symlink_to(real)

    loader = ImageLoader()
    try:
        loader.prefetch_around([link], 0)

        # The worker runs in a background thread, so wait for it to finish.
        deadline = time.monotonic() + 5
        while loader.cache.get(link.resolve()) is None and time.monotonic() < deadline:
            time.sleep(0.01)

        # load_image() looks the image up by its resolved path, so the prefetch
        # must be stored under that key and not duplicated under the symlink.
        assert loader.cache.get(link.resolve()) is not None
        assert loader.cache.get(link) is None
    finally:
        loader.shutdown()


def test_image_cache_get_survives_concurrent_eviction():
    """
    A prefetch thread can evict the key get() is about to return. Without a
    lock the eviction lands between the membership check and the lookup, and
    the KeyError aborts the app from a navigation slot.
    """

    class EvictingDict(collections.OrderedDict):
        go = threading.Event()
        evicted = threading.Event()

        def __contains__(self, key):
            hit = super().__contains__(key)
            if hit and not self.go.is_set():
                self.go.set()  # let the other thread evict the key
                self.evicted.wait(0.2)  # times out when get() holds the lock
            return hit

    cache = ImageCache(capacity=1)
    cache._cache = EvictingDict()
    qimg = QImage(2, 2, QImage.Format.Format_RGB32)
    first, second = Path("first.png"), Path("second.png")
    cache.put(first, qimg, ImageMetadata(path=first))

    def evict():
        EvictingDict.go.wait(1)
        cache.put(second, qimg, ImageMetadata(path=second))
        EvictingDict.evicted.set()

    thread = threading.Thread(target=evict)
    thread.start()
    try:
        assert cache.get(first) is not None
    finally:
        thread.join()


def test_image_viewer_transformations(qapp, sample_images):
    viewer = ImageViewer(enable_opengl=False)
    pixmap = QPixmap(str(sample_images[0]))
    viewer.set_image(pixmap)

    assert viewer._orig_width == 100
    assert viewer._orig_height == 100
    assert viewer._rotation_deg == 0

    # Rotate CW
    viewer.rotate_cw()
    assert viewer._rotation_deg == 90

    # Rotate CCW
    viewer.rotate_ccw()
    assert viewer._rotation_deg == 0

    # Flip
    viewer.flip_horizontal()
    assert viewer._flip_h is True
    viewer.flip_vertical()
    assert viewer._flip_v is True

    # 1:1 Actual size
    viewer.set_actual_size()
    assert viewer._current_zoom == 1.0
    assert viewer._fit_mode is False


def test_main_window_navigation(qapp, sample_images):
    window = MainWindow(initial_path=sample_images[0], enable_opengl=False)

    assert len(window.images) == 3
    assert window.current_index == 0
    assert window.images[window.current_index].name == "img1.png"

    # Next
    window.next_image()
    assert window.current_index == 1
    assert window.images[window.current_index].name == "img2.jpg"

    # Last
    window.last_image()
    assert window.current_index == 2

    # First
    window.first_image()
    assert window.current_index == 0

    # Prev wraps around
    window.prev_image()
    assert window.current_index == 2

    window.close()

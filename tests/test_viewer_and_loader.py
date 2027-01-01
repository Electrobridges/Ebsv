import collections
import os
import threading
import time

import pytest
from pathlib import Path
from PIL import Image, ImageDraw

from PyQt6.QtCore import QPoint, QPointF, Qt
from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QImage, QMouseEvent, QPixmap, QWheelEvent

from ebsv.constants import ZOOM_FACTOR_IN, ZOOM_FACTOR_OUT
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


def test_image_loader_static_tga(qapp, tmp_path):
    # The desktop entry offers EBSV as a handler for image/x-tga.
    path = tmp_path / "img.tga"
    Image.new("RGB", (8, 6), color="red").save(path)

    loader = ImageLoader()
    pixmap, movie, meta = loader.load_image(path)

    assert pixmap is not None
    assert not pixmap.isNull()
    assert movie is None
    assert (meta.width, meta.height) == (8, 6)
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


@pytest.mark.skipif(os.geteuid() == 0, reason="root can read every directory")
def test_image_loader_reports_an_error_when_the_folder_stops_being_searchable(qapp, tmp_path):
    folder = tmp_path / "imgs"
    folder.mkdir()
    first = folder / "a.png"
    second = folder / "b.png"
    Image.new("RGB", (10, 10), color="red").save(first)
    Image.new("RGB", (10, 10), color="blue").save(second)

    loader = ImageLoader()
    loader.load_image(first)  # listed and cached while the folder was reachable
    folder.chmod(0)
    try:
        # Navigating to an image whose folder can no longer be searched must
        # end in an error the window can show, not in an exception.
        pixmap, movie, meta = loader.load_image(second)
    finally:
        folder.chmod(0o700)
        loader.shutdown()

    assert pixmap is None
    assert movie is None
    assert meta.error
    assert meta.file_size == 0


def test_image_loader_survives_a_file_that_vanishes_between_exists_and_stat(qapp, sample_images, monkeypatch):
    target = sample_images[0].resolve()
    real_exists, real_stat = Path.exists, Path.stat

    def exists(self):
        return True if self == target else real_exists(self)

    def stat(self, *args, **kwargs):
        if self == target:
            raise FileNotFoundError(2, "No such file or directory", str(self))
        return real_stat(self, *args, **kwargs)

    monkeypatch.setattr(Path, "exists", exists)
    monkeypatch.setattr(Path, "stat", stat)

    loader = ImageLoader()
    pixmap, movie, meta = loader.load_image(target)
    loader.shutdown()

    assert pixmap is not None and not pixmap.isNull()
    assert meta.error is None
    assert meta.file_size == 0


def _record_submissions(loader):
    """
    Replaces the executor's submit() with one that only records what would run,
    so that a test can look at the queue while every task is still pending.
    """
    queued = []
    loader._executor.submit = lambda worker, path: queued.append(path)
    return queued


def _make_pngs(tmp_path, count):
    paths = []
    for i in range(count):
        path = tmp_path / f"img{i}.png"
        Image.new("RGB", (20, 20), color="green").save(path)
        paths.append(path)
    return paths


def test_prefetch_queues_each_image_once_in_a_short_folder(qapp, tmp_path):
    """
    With fewer images than the prefetch window the indices wrap around and
    point at the same file several times; it has to be queued only once.
    """
    paths = _make_pngs(tmp_path, 3)

    loader = ImageLoader()
    try:
        loader.load_image(paths[0])  # the current image is already cached
        queued = _record_submissions(loader)

        loader.prefetch_around(paths, 0)

        # Ahead: 1, 2, 0 (cached). Behind: 2, 1.
        assert sorted(queued) == sorted([paths[1].resolve(), paths[2].resolve()])
    finally:
        loader.shutdown()


def test_prefetch_does_not_queue_an_image_that_is_still_being_decoded(qapp, tmp_path):
    """
    Stepping to the next image moves the prefetch window over images whose
    decode is still queued or running. Queueing them again would leave the
    workers decoding copies instead of the images further ahead.
    """
    paths = _make_pngs(tmp_path, 10)

    loader = ImageLoader()
    try:
        queued = _record_submissions(loader)

        loader.prefetch_around(paths, 0)  # 1, 2, 3, 9, 8
        loader.prefetch_around(paths, 1)  # 2, 3, 4, 0, 9: only 4 and 0 are new

        assert len(queued) == len(set(queued)) == 7
        assert paths[4].resolve() in queued
    finally:
        loader.shutdown()


def test_prefetch_queues_an_image_again_once_its_worker_is_done(qapp, tmp_path):
    """
    A path leaves the pending set when its worker finishes, so an image that
    could not be decoded is retried instead of being skipped forever.
    """
    # Not really PNGs: both decoders fail, so nothing ends up in the cache.
    paths = []
    for i in range(3):
        path = tmp_path / f"broken{i}.png"
        path.write_text("not an image")
        paths.append(path)

    loader = ImageLoader()
    try:
        submitted = []
        real_submit = loader._executor.submit

        def counting_submit(worker, path):
            submitted.append(path)
            return real_submit(worker, path)

        loader._executor.submit = counting_submit

        # The workers hold at the gate, so that none of them can finish (and
        # free its path) while a prefetch call is still going through the list.
        gate = threading.Event()
        real_worker = loader._prefetch_worker

        def gated_worker(path):
            gate.wait(5)
            real_worker(path)

        loader._prefetch_worker = gated_worker

        loader.prefetch_around(paths, 0)
        assert len(submitted) == 3

        gate.set()
        # The workers run in background threads, so wait for them to finish.
        deadline = time.monotonic() + 5
        while loader._pending and time.monotonic() < deadline:
            time.sleep(0.01)
        assert not loader._pending

        gate = threading.Event()
        loader.prefetch_around(paths, 0)
        assert len(submitted) == 6
        gate.set()
    finally:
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


@pytest.fixture
def zoomed_viewer(qapp, tmp_path):
    """A shown viewer with an image larger than its viewport, at 100 % zoom."""
    image_path = tmp_path / "big.png"
    Image.new("RGB", (2000, 1500), color="red").save(image_path)

    viewer = ImageViewer(enable_opengl=False)
    viewer.resize(400, 300)
    viewer.show()
    viewer.set_image(QPixmap(str(image_path)))
    viewer.set_actual_size()
    QApplication.processEvents()
    yield viewer
    viewer.close()


def _wheel(viewer, pos, angle_delta):
    """Delivers one wheel notch (120 = zoom in, -120 = zoom out) at `pos`."""
    viewer.wheelEvent(
        QWheelEvent(
            QPointF(pos),
            QPointF(viewer.mapToGlobal(pos)),
            QPoint(0, 0),
            QPoint(0, angle_delta),
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
            Qt.ScrollPhase.NoScrollPhase,
            False,
        )
    )


def _drag(viewer, button, positions):
    """Presses `button` at the first position, moves through the rest, releases."""

    def _event(kind, pos, pressed):
        return QMouseEvent(
            kind,
            QPointF(pos),
            QPointF(viewer.mapToGlobal(pos)),
            button,
            pressed,
            Qt.KeyboardModifier.NoModifier,
        )

    viewer.mousePressEvent(_event(QMouseEvent.Type.MouseButtonPress, positions[0], button))
    for pos in positions[1:]:
        viewer.mouseMoveEvent(_event(QMouseEvent.Type.MouseMove, pos, button))
    viewer.mouseReleaseEvent(
        _event(QMouseEvent.Type.MouseButtonRelease, positions[-1], Qt.MouseButton.NoButton)
    )


def test_wheel_zoom_keeps_the_point_under_the_cursor(zoomed_viewer):
    viewer = zoomed_viewer
    zoom = viewer._current_zoom

    # Off-centre: the view has to follow the cursor instead of scaling around
    # its own centre. The image is larger than the viewport, so the view can
    # always follow: zooming in, or one notch out, never reaches its edge.
    cursor = QPoint(120, 90)
    anchor = viewer.mapToScene(cursor)
    for _ in range(3):
        _wheel(viewer, cursor, 120)
    assert viewer._current_zoom == pytest.approx(zoom * ZOOM_FACTOR_IN**3)
    assert viewer._fit_mode is False
    assert (viewer.mapToScene(cursor) - anchor).manhattanLength() < 0.5

    _wheel(viewer, cursor, -120)
    assert viewer._current_zoom == pytest.approx(zoom * ZOOM_FACTOR_IN**3 * ZOOM_FACTOR_OUT)
    assert (viewer.mapToScene(cursor) - anchor).manhattanLength() < 0.5


@pytest.mark.parametrize("button", [Qt.MouseButton.LeftButton, Qt.MouseButton.MiddleButton])
def test_drag_pans_the_image_by_the_drag_distance(zoomed_viewer, button):
    viewer = zoomed_viewer
    anchor = QPoint(200, 150)
    before = viewer.mapToScene(anchor)

    _drag(viewer, button, [QPoint(200, 150), QPoint(170, 120), QPoint(140, 100)])

    # At 100 % zoom one pixel dragged is one pixel of the image, and the image
    # follows the cursor: the point that was under the anchor has moved with it.
    moved = viewer.mapToScene(anchor) - before
    assert moved.x() == pytest.approx(60, abs=0.5)
    assert moved.y() == pytest.approx(50, abs=0.5)
    assert viewer._is_panning is False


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

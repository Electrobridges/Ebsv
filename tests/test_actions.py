import os
import threading
import time

import pytest
from PIL import Image, features

from PyQt6.QtWidgets import QApplication, QFileDialog, QLineEdit, QMessageBox
from PyQt6.QtCore import QMimeData, QPointF, QTimer, Qt, QUrl
from PyQt6.QtGui import QDropEvent

from ebsv.constants import APP_TITLE
from ebsv.image_loader import ImageLoader
from ebsv.window import MainWindow


def _drop_url(window, url):
    """Delivers a drop of a single URL to the window and returns the event."""
    mime = QMimeData()
    mime.setUrls([url])
    # QDropEvent keeps a reference to the mime data, so both must outlive the call.
    event = QDropEvent(
        QPointF(0, 0),
        Qt.DropAction.CopyAction,
        mime,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    window.dropEvent(event)
    return event


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


@pytest.fixture
def temp_images(tmp_path):
    p1 = tmp_path / "img1.png"
    Image.new("RGB", (80, 80), color="green").save(p1)
    p2 = tmp_path / "img2.png"
    Image.new("RGB", (80, 80), color="yellow").save(p2)
    return [p1, p2]


def test_zoom_and_hud_updates(qapp, temp_images):
    window = MainWindow(initial_path=temp_images[0], enable_opengl=False)
    
    # Zoom in
    initial_zoom = window.viewer._current_zoom
    window.viewer.zoom_in()
    assert window.viewer._current_zoom > initial_zoom
    assert window.viewer._fit_mode is False

    # Fit again
    window.viewer.fit_to_window()
    assert window.viewer._fit_mode is True

    # Toggle HUD
    pinned = window.hud.toggle_pin()
    assert pinned is False  # initial is True, toggled to False

    window.close()


@pytest.mark.parametrize("message", ["OK", "Copiado al portapapeles"])
def test_toast_is_centered_for_every_message(qapp, temp_images, message):
    window = MainWindow(initial_path=temp_images[0], enable_opengl=False)
    window.show()

    window.toast.show_message(message)

    # The toast is sized to its text, so it can only be centered once it has one.
    toast = window.toast
    assert toast.text() == message
    assert toast.x() == (window.width() - toast.width()) // 2
    window.close()


def test_empty_directory_resets_title(qapp, temp_images, tmp_path):
    empty_dir = tmp_path / "empty"
    empty_dir.mkdir()

    window = MainWindow(initial_path=temp_images[0], enable_opengl=False)
    assert "img1.png" in window.windowTitle()

    window.load_target(empty_dir)

    assert window.images == []
    assert window.windowTitle() == APP_TITLE
    window.close()


@pytest.fixture
def locked_dir(tmp_path):
    """Creates a directory with the given mode and restores it afterwards.

    `populate` runs before the mode is applied, while the directory can still
    be written to.
    """
    created = []

    def _create(name, mode, populate=None):
        path = tmp_path / name
        path.mkdir()
        if populate is not None:
            populate(path)
        path.chmod(mode)
        created.append(path)
        return path

    yield _create
    for path in created:
        path.chmod(0o755)


@pytest.mark.skipif(os.geteuid() == 0, reason="root can read every directory")
def test_unreadable_directory_is_not_reported_as_empty(qapp, temp_images, locked_dir):
    locked = locked_dir("locked", 0o000, lambda d: (d / "a.png").touch())

    window = MainWindow(initial_path=temp_images[0], enable_opengl=False)
    window.load_target(locked)

    assert window.images == []
    assert window.current_index == -1
    assert window.windowTitle() == APP_TITLE
    assert "No se pudo leer el directorio" in window.toast.text()
    window.close()


@pytest.mark.skipif(os.geteuid() == 0, reason="root can read every directory")
def test_path_that_cannot_be_examined_is_reported(qapp, temp_images, locked_dir):
    # Without search permission on the folder, even stat() on the file fails
    # and is_dir()/is_file() raise instead of answering False.
    locked = locked_dir("locked", 0o000, lambda d: (d / "a.png").touch())

    window = MainWindow(initial_path=temp_images[0], enable_opengl=False)
    window.load_target(locked / "a.png")

    assert "img1.png" in window.windowTitle()  # the previous image is kept
    assert "No se pudo acceder a la ruta" in window.toast.text()
    window.close()


@pytest.mark.skipif(os.geteuid() == 0, reason="root can read every directory")
def test_image_in_unreadable_folder_is_shown_alone(qapp, locked_dir):
    # The folder can be entered but not listed: the chosen image still opens.
    noread = locked_dir(
        "noread",
        0o111,
        lambda d: Image.new("RGB", (40, 40), color="blue").save(d / "c.png"),
    )

    window = MainWindow(initial_path=noread / "c.png", enable_opengl=False)

    assert [p.name for p in window.images] == ["c.png"]
    assert "c.png" in window.windowTitle()
    window.close()


def test_delete_action(qapp, temp_images):
    window = MainWindow(initial_path=temp_images[0], enable_opengl=False)
    assert len(window.images) == 2

    # Delete current image
    window.delete_current_image()
    assert len(window.images) == 1
    assert window.current_index == 0
    assert window.images[0].name == "img2.png"

    # Delete last remaining image
    window.delete_current_image()
    assert len(window.images) == 0
    assert window.current_index == -1

    window.close()


def test_closing_the_window_cancels_queued_prefetches(qapp, tmp_path, monkeypatch):
    for i in range(6):
        Image.new("RGB", (40, 40), color="green").save(tmp_path / f"img{i}.png")

    started = []
    release = threading.Event()

    def slow_worker(self, path):
        started.append(path)
        release.wait(5)

    monkeypatch.setattr(ImageLoader, "_prefetch_worker", slow_worker)

    # Opening the folder queues the prefetch of the five images around the first
    # one: two start on the executor threads and three wait for a free one.
    window = MainWindow(initial_path=tmp_path, enable_opengl=False)
    window.close()
    release.set()
    time.sleep(0.5)

    # Only the two workers that were already running may decode; the rest are
    # dropped, instead of keeping the process alive until they finish.
    assert len(started) <= 2


def test_clipboard_copy(qapp, temp_images):
    window = MainWindow(initial_path=temp_images[0], enable_opengl=False)
    window.copy_to_clipboard()
    
    clipboard = QApplication.clipboard()
    assert not clipboard.image().isNull()
    assert window.toast.text() == "📋 Copiado al portapapeles"
    window.close()


def test_clipboard_copy_applies_exif_orientation(qapp, tmp_path):
    # Cameras and phones store the frame sideways and tag it with an EXIF
    # orientation. The viewer shows the upright image, so the clipboard has
    # to carry the upright image as well.
    photo = tmp_path / "photo.jpg"
    image = Image.new("RGB", (40, 20), color="red")
    exif = image.getexif()
    exif[0x0112] = 6  # Orientation: rotate 90° clockwise to display
    image.save(photo, "JPEG", exif=exif)

    window = MainWindow(initial_path=photo, enable_opengl=False)
    assert (window.current_meta.width, window.current_meta.height) == (20, 40)

    window.copy_to_clipboard()

    copied = QApplication.clipboard().image()
    assert (copied.width(), copied.height()) == (20, 40)
    window.close()


@pytest.mark.skipif(not features.check("avif"), reason="Pillow cannot write AVIF")
def test_clipboard_copy_uses_the_loader_fallback(qapp, tmp_path):
    # Qt has no AVIF plugin, so the viewer can only show the image through the
    # Pillow fallback. Copying has to hand over that same decoded image instead
    # of failing on what is on screen.
    photo = tmp_path / "photo.avif"
    Image.new("RGB", (40, 20), color="red").save(photo, "AVIF")

    window = MainWindow(initial_path=photo, enable_opengl=False)
    assert window.current_meta.error is None

    # Other tests leave an image in the clipboard, so start from an empty one.
    clipboard = QApplication.clipboard()
    clipboard.clear()

    window.copy_to_clipboard()

    copied = clipboard.image()
    assert (copied.width(), copied.height()) == (40, 20)
    assert window.toast.text() == "📋 Copiado al portapapeles"
    window.close()


@pytest.mark.parametrize("wl_copy", ["missing", "fails"])
def test_clipboard_copy_reports_failure_when_nothing_is_copied(qapp, tmp_path, monkeypatch, wl_copy):
    # Qt cannot decode this file, so neither the Qt clipboard nor wl-copy gets an image.
    broken = tmp_path / "broken.png"
    broken.write_text("not an image")

    if wl_copy == "missing":
        monkeypatch.setattr("ebsv.window.shutil.which", lambda cmd: None)
    else:
        def _raise(*args, **kwargs):
            raise OSError("wl-copy failed")

        monkeypatch.setattr("ebsv.window.shutil.which", lambda cmd: f"/usr/bin/{cmd}")
        monkeypatch.setattr("ebsv.window.subprocess.Popen", _raise)

    # Other tests leave an image in the clipboard, so start from an empty one.
    clipboard = QApplication.clipboard()
    clipboard.clear()

    window = MainWindow(initial_path=broken, enable_opengl=False)
    window.copy_to_clipboard()

    assert clipboard.image().isNull()
    assert window.toast.text() != "📋 Copiado al portapapeles"
    assert "No se pudo copiar" in window.toast.text()
    window.close()


@pytest.mark.parametrize(
    "name, expected_mime",
    [
        ("img.png", "image/png"),
        ("img.jpg", "image/jpeg"),
        ("img.jpeg", "image/jpeg"),
        ("img.jpe", "image/jpeg"),
        ("img.jfif", "image/jpeg"),
        ("img.webp", "image/webp"),
        ("img.gif", "image/gif"),
        ("img.bmp", None),
        ("img.tiff", None),
        ("img.svg", None),
    ],
)
def test_clipboard_wl_copy_mime_matches_file(qapp, tmp_path, monkeypatch, name, expected_mime):
    image_path = tmp_path / name
    if name.endswith(".svg"):
        image_path.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"/>')
    else:
        Image.new("RGB", (10, 10), color="red").save(image_path)

    calls = []
    monkeypatch.setattr("ebsv.window.shutil.which", lambda cmd: f"/usr/bin/{cmd}")
    monkeypatch.setattr("ebsv.window.subprocess.Popen", lambda *args, **kwargs: calls.append(args))

    window = MainWindow(initial_path=image_path, enable_opengl=False)
    window.copy_to_clipboard()
    window.close()

    if expected_mime is None:
        assert calls == []
    else:
        assert len(calls) == 1
        assert calls[0][0] == ["wl-copy", "--type", expected_mime]


@pytest.mark.parametrize(
    "url",
    [
        "https://example.com/photo.png",
        "ftp://example.com/photo.png",
        "photo.png",
        "file:",
    ],
)
def test_drop_non_local_url_keeps_current_images(qapp, temp_images, tmp_path, monkeypatch, url):
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    Image.new("RGB", (10, 10), color="blue").save(cwd / "from_cwd.png")
    monkeypatch.chdir(cwd)

    window = MainWindow(initial_path=temp_images[0], enable_opengl=False)
    assert [p.name for p in window.images] == ["img1.png", "img2.png"]

    event = _drop_url(window, QUrl(url))

    assert [p.name for p in window.images] == ["img1.png", "img2.png"]
    assert not event.isAccepted()
    window.close()


@pytest.mark.skipif(os.geteuid() == 0, reason="root can read every directory")
def test_drop_of_path_that_cannot_be_examined_is_ignored(qapp, temp_images, locked_dir):
    # Without search permission on the folder, even stat() on the file fails and
    # exists() raises instead of answering False (Python 3.10-3.13).
    locked = locked_dir("locked", 0o000, lambda d: (d / "a.png").touch())

    window = MainWindow(initial_path=temp_images[0], enable_opengl=False)

    event = _drop_url(window, QUrl.fromLocalFile(str(locked / "a.png")))

    assert [p.name for p in window.images] == ["img1.png", "img2.png"]
    assert not event.isAccepted()
    window.close()


def test_drop_local_file_loads_its_directory(qapp, temp_images, tmp_path):
    other_dir = tmp_path / "other"
    other_dir.mkdir()
    dropped = other_dir / "dropped.png"
    Image.new("RGB", (10, 10), color="blue").save(dropped)

    window = MainWindow(initial_path=temp_images[0], enable_opengl=False)

    event = _drop_url(window, QUrl.fromLocalFile(str(dropped)))

    assert window.images == [dropped.resolve()]
    assert window.current_index == 0
    assert event.isAccepted()
    window.close()


def test_slideshow_started_with_f5_uses_three_seconds(qapp, temp_images):
    window = MainWindow(initial_path=temp_images[0], enable_opengl=False)

    window.toggle_slideshow()
    assert window._slideshow_timer.isActive()
    assert window._slideshow_timer.interval() == 3000
    assert "3s" in window.toast.text()

    window.toggle_slideshow()
    assert not window._slideshow_timer.isActive()
    assert "detenida" in window.toast.text()
    window.close()


def test_slideshow_started_from_the_cli_is_toggled_by_f5(qapp, temp_images):
    # What `ebsv --slideshow 0.5` does: the window owns the timer, so F5 has to
    # stop that same slideshow and start it again at the same interval.
    window = MainWindow(initial_path=temp_images[0], enable_opengl=False)
    window.start_slideshow(0.5)
    assert window._slideshow_timer.isActive()
    assert window._slideshow_timer.interval() == 500

    window.toggle_slideshow()
    assert not window._slideshow_timer.isActive()
    assert "detenida" in window.toast.text()

    window.toggle_slideshow()
    assert window._slideshow_timer.isActive()
    assert window._slideshow_timer.interval() == 500
    assert "0.5s" in window.toast.text()
    window.close()


def _drive_save_dialog(monkeypatch, typed_name, replace=False):
    """
    Types `typed_name` in the real "Guardar imagen como..." dialog and clicks
    Save (`typed_name=None` cancels instead). Returns the texts of the
    overwrite confirmations that Qt showed, answered with Yes if `replace`.
    """
    prompts = []

    def fake_exec(dialog):
        if typed_name is None:
            return 0
        dialog.findChild(QLineEdit).setText(typed_name)

        # Qt asks about overwriting from accept(), with a message box of its
        # own that no Python patch reaches: answer it from the event loop that
        # the box opens, and stop the timer so it cannot answer anything else.
        timer = QTimer()

        def answer():
            box = QApplication.activeModalWidget()
            if isinstance(box, QMessageBox):
                timer.stop()
                prompts.append(box.text())
                button = QMessageBox.StandardButton.Yes if replace else QMessageBox.StandardButton.No
                box.button(button).click()

        timer.setInterval(20)
        timer.timeout.connect(answer)
        timer.start()
        try:
            dialog.accept()
        finally:
            timer.stop()
        return dialog.result()

    # The static helper would open a modal dialog that nothing can answer; it
    # also returns the name as typed, without any default suffix.
    monkeypatch.setattr(
        QFileDialog, "getSaveFileName", staticmethod(lambda *args, **kwargs: (typed_name, ""))
    )
    monkeypatch.setattr(QFileDialog, "exec", fake_exec)
    return prompts


def test_save_as_adds_the_original_extension_when_none_is_typed(qapp, temp_images, monkeypatch):
    window = MainWindow(initial_path=temp_images[0], enable_opengl=False)
    _drive_save_dialog(monkeypatch, "copia")

    window.save_file_as_dialog()

    # A copy saved without extension is not listed when its folder is opened.
    folder = temp_images[0].parent
    assert not (folder / "copia").exists()
    assert (folder / "copia.png").read_bytes() == temp_images[0].read_bytes()
    assert window.toast.text() == "💾 Guardado: copia.png"
    window.close()


def test_save_as_keeps_the_typed_extension(qapp, temp_images, monkeypatch):
    window = MainWindow(initial_path=temp_images[0], enable_opengl=False)
    prompts = _drive_save_dialog(monkeypatch, "copia.jpg")

    window.save_file_as_dialog()

    folder = temp_images[0].parent
    assert (folder / "copia.jpg").read_bytes() == temp_images[0].read_bytes()
    assert prompts == []
    window.close()


def test_save_as_asks_before_replacing_a_file_with_the_added_extension(qapp, temp_images, monkeypatch):
    # The dialog only asks about the name as typed ("copia", which does not
    # exist). Once the extension is added, "copia.png" is the file that would
    # be written, so Qt has to ask about that one too.
    existing = temp_images[0].parent / "copia.png"
    existing.write_bytes(b"EXISTENTE")
    window = MainWindow(initial_path=temp_images[0], enable_opengl=False)
    prompts = _drive_save_dialog(monkeypatch, "copia", replace=False)

    window.save_file_as_dialog()

    assert len(prompts) == 1 and "copia.png" in prompts[0]
    assert existing.read_bytes() == b"EXISTENTE"
    assert not (temp_images[0].parent / "copia").exists()
    window.close()


def test_save_as_replaces_a_file_with_the_added_extension_when_accepted(qapp, temp_images, monkeypatch):
    existing = temp_images[0].parent / "copia.png"
    existing.write_bytes(b"EXISTENTE")
    window = MainWindow(initial_path=temp_images[0], enable_opengl=False)
    _drive_save_dialog(monkeypatch, "copia", replace=True)

    window.save_file_as_dialog()

    assert existing.read_bytes() == temp_images[0].read_bytes()
    window.close()


def test_save_as_cancelled_writes_nothing(qapp, temp_images, monkeypatch):
    window = MainWindow(initial_path=temp_images[0], enable_opengl=False)
    _drive_save_dialog(monkeypatch, None)

    window.save_file_as_dialog()

    assert sorted(p.name for p in temp_images[0].parent.iterdir()) == ["img1.png", "img2.png"]
    window.close()

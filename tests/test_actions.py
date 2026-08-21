import pytest
from PIL import Image

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt

from ebsv.window import MainWindow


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


def test_clipboard_copy(qapp, temp_images):
    window = MainWindow(initial_path=temp_images[0], enable_opengl=False)
    window.copy_to_clipboard()
    
    clipboard = QApplication.clipboard()
    assert not clipboard.image().isNull()
    window.close()

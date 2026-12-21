import pytest
from PIL import Image

from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from ebsv.window import MainWindow


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


@pytest.fixture
def window(qapp, tmp_path):
    for name in ("img1.png", "img2.png", "img3.png"):
        Image.new("RGB", (80, 80), color="green").save(tmp_path / name)

    window = MainWindow(initial_path=tmp_path / "img1.png", enable_opengl=False)
    window.show()
    yield window
    window.close()


def press(window, key, modifiers=Qt.KeyboardModifier.NoModifier):
    QTest.keyClick(window, key, modifiers)
    QApplication.processEvents()


def test_r_and_shift_r_rotate_in_opposite_directions(window):
    assert window.viewer._rotation_deg == 0

    press(window, Qt.Key.Key_R)
    assert window.viewer._rotation_deg == 90

    press(window, Qt.Key.Key_R, Qt.KeyboardModifier.ShiftModifier)
    assert window.viewer._rotation_deg == 0

    press(window, Qt.Key.Key_R, Qt.KeyboardModifier.ShiftModifier)
    assert window.viewer._rotation_deg == 270


def test_g_and_shift_g_jump_to_first_and_last_image(window):
    press(window, Qt.Key.Key_Right)
    assert window.current_index == 1

    press(window, Qt.Key.Key_G, Qt.KeyboardModifier.ShiftModifier)
    assert window.current_index == 2

    press(window, Qt.Key.Key_G)
    assert window.current_index == 0


def test_page_down_and_page_up_navigate(window):
    press(window, Qt.Key.Key_PageDown)
    assert window.current_index == 1

    press(window, Qt.Key.Key_PageUp)
    assert window.current_index == 0

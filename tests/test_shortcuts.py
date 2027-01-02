import pytest
from PIL import Image

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QAction, QShortcut
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QFileDialog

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


@pytest.mark.parametrize("key, zooms_in", [(Qt.Key.Key_Plus, True), (Qt.Key.Key_Minus, False)])
def test_keypad_plus_and_minus_zoom(window, key, zooms_in):
    window.viewer.set_actual_size()

    press(window, key, Qt.KeyboardModifier.KeypadModifier)

    assert (window.viewer._current_zoom > 1.0) is zooms_in


@pytest.mark.parametrize(
    "modifiers",
    [
        Qt.KeyboardModifier.ControlModifier,
        Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier,
    ],
)
def test_ctrl_s_saves_a_copy(window, monkeypatch, modifiers):
    """Ctrl+S is the shortcut the README and the shortcuts dialog document."""
    opened = []

    def _record(dialog):
        opened.append(dialog)
        return 0  # cancelled, so nothing is written

    # The action opens a real file dialog, which would block the test.
    monkeypatch.setattr(QFileDialog, "exec", _record)

    press(window, Qt.Key.Key_S, modifiers)

    assert len(opened) == 1
    assert opened[0].acceptMode() == QFileDialog.AcceptMode.AcceptSave


def test_every_shortcut_can_fire(window):
    """No shortcut is registered twice or with a key Qt does not know.

    Qt leaves an ambiguous shortcut alone (two entries for the same key
    combination) and can never match an unknown key, so in both cases the
    shortcut is silently dead.
    """
    sequences = [shortcut.key() for shortcut in window.findChildren(QShortcut)]
    sequences += [
        sequence
        for action in window.findChildren(QAction)
        for sequence in action.shortcuts()
    ]
    assert sequences

    seen = set()
    for sequence in sequences:
        assert sequence.count() == 1
        combination = sequence[0]
        assert combination.key() != Qt.Key.Key_unknown, sequence.toString()
        assert combination not in seen, sequence.toString()
        seen.add(combination)

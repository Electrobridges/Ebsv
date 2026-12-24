import pytest
from pathlib import Path
from PIL import Image

from PyQt6.QtWidgets import QApplication

from ebsv.window import MainWindow
from ebsv.dialogs import ShortcutsDialog, AboutDialog


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


@pytest.fixture
def sample_image(tmp_path):
    p = tmp_path / "menu_test.png"
    Image.new("RGB", (60, 60), color="blue").save(p)
    return p


def test_menubar_structure_and_actions(qapp, sample_image):
    window = MainWindow(initial_path=sample_image, enable_opengl=False)
    menubar = window.menuBar()
    assert menubar is not None

    # Check top-level menus
    menu_titles = [m.title() for m in menubar.findChildren(type(menubar.addMenu("")))]
    assert "&Archivo" in menu_titles
    assert "&Ver" in menu_titles
    assert "&Imagen" in menu_titles
    assert "&Navegación" in menu_titles
    assert "A&yuda" in menu_titles

    # Test toggle menubar
    window.show()
    assert menubar.isHidden() is False
    window.toggle_menubar()
    assert menubar.isHidden() is True
    window.toggle_menubar()
    assert menubar.isHidden() is False

    # Test toggle slideshow
    assert window._slideshow_timer is None or not window._slideshow_timer.isActive()
    window.toggle_slideshow()
    assert window._slideshow_timer.isActive() is True
    window.toggle_slideshow()
    assert window._slideshow_timer.isActive() is False

    window.close()


def test_fullscreen_started_after_show_hides_and_restores_the_menubar(qapp, sample_image):
    """The sequence main() uses for --fullscreen: show(), then toggle_fullscreen()."""
    window = MainWindow(initial_path=sample_image, enable_opengl=False)
    window.show()
    window.toggle_fullscreen()
    assert window.isFullScreen() is True
    assert window.menuBar().isVisible() is False

    window.toggle_fullscreen()
    assert window.isFullScreen() is False
    assert window.menuBar().isVisible() is True

    window.close()


def test_dialogs_instantiation(qapp):
    sc_dlg = ShortcutsDialog()
    assert sc_dlg.windowTitle() == "Atajos de Teclado - EBSV"
    sc_dlg.close()

    ab_dlg = AboutDialog()
    assert ab_dlg.windowTitle() == "Acerca de EBSV"
    ab_dlg.close()

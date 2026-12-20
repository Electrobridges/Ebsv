import pytest

from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from ebsv.hud import ToastNotification


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app


def test_toast_stays_visible_for_the_whole_duration(qapp):
    toast = ToastNotification()

    # First message: let it fade in, time out and fade out completely.
    toast.show_message("primero", duration_ms=50)
    QTest.qWait(400)
    assert not toast.isVisible()

    # From the second message on, the toast must still be on screen after the
    # fade-in has finished (200 ms) and before its timeout.
    toast.show_message("segundo", duration_ms=600)
    QTest.qWait(400)
    assert toast.isVisible()

    # ... and it must be hidden once its timeout and fade-out have elapsed.
    QTest.qWait(600)
    assert not toast.isVisible()

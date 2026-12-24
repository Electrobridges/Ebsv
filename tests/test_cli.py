import sys

import pytest

from ebsv.cli import main, parse_args


def test_cli_parse_defaults():
    args = parse_args([])
    assert args.path is None
    assert args.fullscreen is False
    assert args.no_gpu is False
    assert args.slideshow == 0.0


def test_cli_parse_flags():
    args = parse_args(["/path/to/pic.png", "--fullscreen", "--no-gpu", "-s", "2.5"])
    assert args.path == "/path/to/pic.png"
    assert args.fullscreen is True
    assert args.no_gpu is True
    assert args.slideshow == 2.5


@pytest.mark.parametrize(
    "value, message",
    [
        ("0.0005", "at least 0.001 seconds"),
        ("inf", "finite"),
        ("-inf", "finite"),
        ("nan", "finite"),
        ("1e308", "at most 2147483.647"),
        ("2147483.648", "at most 2147483.647"),
    ],
)
def test_cli_rejects_unusable_slideshow_intervals(value, message, capsys):
    with pytest.raises(SystemExit) as excinfo:
        parse_args([f"--slideshow={value}"])
    assert excinfo.value.code == 2
    assert message in capsys.readouterr().err


@pytest.mark.parametrize("value", ["0.001", "2147483.647", "0", "-1"])
def test_cli_accepts_slideshow_intervals(value):
    assert parse_args([f"--slideshow={value}"]).slideshow == float(value)


def test_main_fullscreen_goes_through_toggle_fullscreen(monkeypatch):
    """--fullscreen must hide the menu bar, as F11 does.

    showFullScreen() on its own leaves the menu bar on top of the image, and
    toggle_fullscreen() only remembers the menu bar it saw while it was visible.
    """
    calls = []

    class FakeWindow:
        def __init__(self, **kwargs):
            pass

        def show(self):
            calls.append("show")

        def showFullScreen(self):
            calls.append("showFullScreen")

        def toggle_fullscreen(self):
            calls.append("toggle_fullscreen")

    class FakeApp:
        def __init__(self, argv):
            pass

        def __getattr__(self, name):
            return lambda *args, **kwargs: 0

    monkeypatch.setattr("ebsv.cli.QApplication", FakeApp)
    monkeypatch.setattr("ebsv.cli.MainWindow", FakeWindow)
    monkeypatch.setattr("ebsv.cli.get_app_icon", lambda: None)
    monkeypatch.setattr(sys, "argv", ["ebsv", "--fullscreen"])

    with pytest.raises(SystemExit):
        main()

    assert calls == ["show", "toggle_fullscreen"]


def test_main_hands_the_slideshow_to_the_window(monkeypatch):
    """--slideshow must start the window's own timer, the one F5 toggles.

    A timer of its own would keep advancing images after F5 stopped the
    slideshow, and F5 would start a second one on top of it.
    """
    started = []

    class FakeWindow:
        def __init__(self, **kwargs):
            pass

        def show(self):
            pass

        def start_slideshow(self, seconds):
            started.append(seconds)

    class FakeApp:
        def __init__(self, argv):
            pass

        def __getattr__(self, name):
            return lambda *args, **kwargs: 0

    monkeypatch.setattr("ebsv.cli.QApplication", FakeApp)
    monkeypatch.setattr("ebsv.cli.MainWindow", FakeWindow)
    monkeypatch.setattr("ebsv.cli.get_app_icon", lambda: None)
    monkeypatch.setattr(sys, "argv", ["ebsv", "--slideshow", "2.5"])

    with pytest.raises(SystemExit):
        main()

    assert started == [2.5]

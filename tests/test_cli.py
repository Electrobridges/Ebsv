import pytest

from ebsv.cli import parse_args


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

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

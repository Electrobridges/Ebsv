import os
from pathlib import Path

import pytest
from PIL import Image

from ebsv.utils import natural_sort_key, format_file_size, is_supported_image, scan_images_in_directory


def test_natural_sort_key():
    files = ["img10.png", "img2.png", "img1.png", "img20.png"]
    sorted_files = sorted(files, key=natural_sort_key)
    assert sorted_files == ["img1.png", "img2.png", "img10.png", "img20.png"]


def test_format_file_size():
    assert format_file_size(500) == "500 B"
    assert format_file_size(2048) == "2.0 KB"
    assert format_file_size(5 * 1024 * 1024) == "5.00 MB"
    assert format_file_size(3 * 1024 * 1024 * 1024) == "3.00 GB"


def test_is_supported_image(tmp_path):
    img_file = tmp_path / "test.png"
    img_file.touch()
    txt_file = tmp_path / "test.txt"
    txt_file.touch()

    assert is_supported_image(img_file) is True
    assert is_supported_image(txt_file) is False


def test_scan_images_in_directory(tmp_path):
    (tmp_path / "a10.jpg").touch()
    (tmp_path / "a2.jpg").touch()
    (tmp_path / "a1.png").touch()
    (tmp_path / "not_image.doc").touch()

    images = scan_images_in_directory(tmp_path)
    names = [p.name for p in images]
    assert names == ["a1.png", "a2.jpg", "a10.jpg"]


def test_scan_images_in_directory_lists_tga(tmp_path):
    # ebsv.desktop advertises image/x-tga, so a TGA has to show up with its folder.
    Image.new("RGB", (4, 3), color="red").save(tmp_path / "a.tga")

    assert [p.name for p in scan_images_in_directory(tmp_path)] == ["a.tga"]


@pytest.mark.skipif(os.geteuid() == 0, reason="root can read every directory")
def test_scan_images_in_directory_raises_when_unreadable(tmp_path):
    locked = tmp_path / "locked"
    locked.mkdir()
    (locked / "a.png").touch()
    locked.chmod(0o000)
    try:
        # An unreadable directory must not look like an empty one.
        with pytest.raises(PermissionError):
            scan_images_in_directory(locked)
    finally:
        locked.chmod(0o755)

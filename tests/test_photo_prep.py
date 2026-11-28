"""Step 2 · photo_prep.py: any uploaded photo → clean, upright, right-sized RGB image."""
from __future__ import annotations

import pillow_heif
import pytest
from PIL import Image

from pruneguide import parameters as P
from pruneguide.photo_prep import PhotoError, prepare


def save_phone_jpeg(path, size=(4032, 3024)):
    """Stored sideways with an EXIF 'rotate 90°' flag and GPS data, like a phone photo.
    A dark strip on the stored image's left edge must end up at the top after turning upright."""
    img = Image.new("RGB", size, (120, 170, 230))
    img.paste((60, 40, 20), (0, 0, 400, size[1]))
    exif = Image.Exif()
    exif[0x0112] = 6                                     # orientation: rotate 90° clockwise
    exif[0x8825] = {1: "N", 2: (46.0, 37.0, 0.0)}        # GPS
    img.save(path, exif=exif.tobytes())
    return path


def test_phone_photo_is_turned_upright(photo_dir):
    img, _ = prepare(save_phone_jpeg(photo_dir / "phone.jpg"))
    assert img.height > img.width                        # portrait after turning
    assert img.getpixel((10, 5))[0] < 100                 # dark strip is now at the top


def test_large_photo_is_shrunk_keeping_its_shape(photo_dir):
    img, info = prepare(save_phone_jpeg(photo_dir / "phone.jpg"))
    assert max(img.size) == P.MAX_PHOTO_SIDE
    assert img.size == (1125, 1500)                      # 3024×4032 shrunk by the same factor
    assert "→" in info


def test_small_enough_photo_keeps_its_size(photo_dir):
    Image.new("RGB", (1000, 800)).save(photo_dir / "ok.png")
    img, info = prepare(photo_dir / "ok.png")
    assert img.size == (1000, 800)
    assert "kept size" in info


def test_metadata_is_removed(photo_dir):
    img, _ = prepare(save_phone_jpeg(photo_dir / "phone.jpg"))
    assert not img.getexif()
    assert not img.info


def test_output_is_always_rgb(photo_dir):
    Image.new("L", (900, 700), 128).save(photo_dir / "grey.png")
    img, _ = prepare(photo_dir / "grey.png")
    assert img.mode == "RGB"


def test_transparent_areas_become_white(photo_dir):
    Image.new("RGBA", (900, 700), (0, 0, 0, 0)).save(photo_dir / "transparent.png")
    img, _ = prepare(photo_dir / "transparent.png")
    assert img.getpixel((5, 5)) == (255, 255, 255)


def test_iphone_heic_is_supported(photo_dir):
    pillow_heif.from_pillow(Image.new("RGB", (4000, 3000), (100, 160, 220))).save(photo_dir / "iphone.heic")
    img, info = prepare(photo_dir / "iphone.heic")
    assert img.size == (1500, 1125)
    assert "HEIF" in info


def test_uploaded_bytes_work_like_a_file(photo_dir):
    path = save_phone_jpeg(photo_dir / "phone.jpg")
    from_file, _ = prepare(path)
    from_bytes, _ = prepare(path.read_bytes())
    assert from_file.size == from_bytes.size


@pytest.mark.parametrize("make, expected", [
    (lambda d: Image.new("RGB", (300, 200)).save(d / "x.jpg") or d / "x.jpg", "too small"),
    (lambda d: (d / "x.txt").write_text("hello") and d / "x.txt", "isn't a photo"),
    (lambda d: Image.new("RGB", (900, 700)).save(d / "x.gif") or d / "x.gif", "aren't supported"),
    (lambda d: d / "missing.jpg", "not found"),
    (lambda d: b"", "empty"),
])
def test_unusable_photos_give_a_clear_message(photo_dir, make, expected):
    with pytest.raises(PhotoError, match=expected):
        prepare(make(photo_dir))

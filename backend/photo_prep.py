"""Step 2 · Prepare photo: any uploaded photo → a clean, upright, right-sized RGB image.

Called once by main.py:   image, info = photo_prep.prepare(photo)

What happens, in order (one internal function per step):

    1. _open()            file path or bytes → opened image          (fails: empty / not an image)
    2. _check_format()    is it JPEG, PNG, HEIC or WEBP?             (fails: other formats)
    3. _make_upright()    apply the phone's "rotate me" flag
    4. _to_rgb()          transparency / greyscale / CMYK → RGB
    5. _strip_metadata()  drop hidden data (GPS location, date, phone model)
    6. _check_size()      enough detail? longer side ≥ MIN_PHOTO_SIDE  (fails: too small)
    7. _shrink()          longer side ≤ MAX_PHOTO_SIDE, shape kept, never enlarged
    8. _describe()        one line for the log, e.g. "4032×3024 HEIF → 3000×2250"

Every failure raises PhotoError with a message written for the user. main.py does not
catch it (the traceback shows where it failed); server.py catches it and shows the message.

All pixel coordinates later in the pipeline (branch lines, cut marks) refer to the image
returned here, so the plan is always drawn in the right place.
Parameters: MAX_PHOTO_SIDE, MIN_PHOTO_SIDE, ALLOWED_FORMATS (parameters.py).
"""
from __future__ import annotations

import io
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from . import parameters as P

try:  # iPhone photos (.heic) need the pillow-heif plugin; without it they fail with a clear message
    from pillow_heif import register_heif_opener
    register_heif_opener()
    HEIF_SUPPORTED = True
except ImportError:
    HEIF_SUPPORTED = False


class PhotoError(Exception):
    """A photo that can't be used. str(error) is a message meant for the user."""


# ── The step called by main.py ───────────────────────────────────────────────
def prepare(photo: Path | str | bytes) -> tuple[Image.Image, str]:
    """Run steps 1–8 on one photo.

    Input:   photo, either a file path (command line) or the raw bytes of an upload (web app)
    Output:  (image, info)
             image: PIL RGB image, upright, no metadata, longer side between MIN and MAX_PHOTO_SIDE
             info:  one line for main.py's log, e.g. "4032×3024 HEIF → 3000×2250"
    Raises:  PhotoError with a user-facing message if the photo can't be used
    """
    img = _open(photo)                                  # 1
    fmt = _check_format(img)                            # 2
    img = _make_upright(img)                            # 3
    original_size = img.size                            # (after turning upright: what the user saw)
    img = _to_rgb(img)                                  # 4
    img = _strip_metadata(img)                          # 5
    _check_size(img)                                    # 6
    img = _shrink(img)                                  # 7
    return img, _describe(original_size, fmt, img)      # 8


# ── 1 · Open ─────────────────────────────────────────────────────────────────
def _open(photo: Path | str | bytes) -> Image.Image:
    """Open a file path or uploaded bytes as an image.

    Input:   path or bytes
    Output:  opened PIL image (still in its original format, rotation and colour mode)
    Why:     the command line gives a path, the web app gives bytes; both end up the same way.
    Raises:  PhotoError if the upload is empty, the file is missing, or it is not an image.
    """
    if isinstance(photo, bytes):
        if not photo:
            raise PhotoError("The upload is empty. Please choose a photo of your tree.")
        source: io.BytesIO | Path = io.BytesIO(photo)
    else:
        source = Path(photo)
        if not source.is_file():
            raise PhotoError(f"Photo not found: {source}")
    try:
        img = Image.open(source)
        img.load()                                      # read the pixels now, so a broken file fails here
    except UnidentifiedImageError:
        hint = "" if HEIF_SUPPORTED else " (iPhone .heic photos need the pillow-heif package)"
        raise PhotoError(f"This file isn't a photo we can read. Please upload a JPG, PNG or HEIC photo{hint}.") from None
    except OSError:
        raise PhotoError("This photo file is damaged. Please take or export it again.") from None
    return img


# ── 2 · Format ───────────────────────────────────────────────────────────────
def _check_format(img: Image.Image) -> str:
    """Make sure the photo is in a supported format.

    Input:   opened image (img.format is set by Pillow when opening, e.g. "JPEG", "HEIF")
    Output:  the format name, for the log
    Why:     other formats (GIF animations, TIFF scans, RAW…) are unusual for phone photos and
             may behave unexpectedly further down; better to say so clearly.
    Raises:  PhotoError if the format is not in parameters.ALLOWED_FORMATS.
    """
    fmt = (img.format or "").upper()
    if fmt not in P.ALLOWED_FORMATS:
        raise PhotoError(f"{fmt or 'This'} files aren't supported. Please upload a JPG, PNG or HEIC photo.")
    return fmt


# ── 3 · Upright ──────────────────────────────────────────────────────────────
def _make_upright(img: Image.Image) -> Image.Image:
    """Turn the photo the way the user saw it on the phone.

    Input:   image as stored in the file
    Output:  image with its pixels actually rotated/flipped, rotation flag removed
    Why:     phones often store a portrait photo sideways plus an EXIF "rotate 90°" flag.
             Without this, the tree would lie on its side and every angle would be off by 90°.
    """
    return ImageOps.exif_transpose(img)


# ── 4 · RGB ──────────────────────────────────────────────────────────────────
def _to_rgb(img: Image.Image) -> Image.Image:
    """Convert to plain 3-channel colour.

    Input:   image in any colour mode (RGBA, LA, P palette, L greyscale, CMYK…)
    Output:  RGB image
    Why:     the tree finder expects exactly red/green/blue. Transparent areas are put on white
             (not black) so they can't be mistaken for dark branches.
    """
    if img.mode == "RGB":
        return img
    if "A" in img.getbands() or img.mode == "P":
        rgba = img.convert("RGBA")
        background = Image.new("RGB", rgba.size, (255, 255, 255))
        background.paste(rgba, mask=rgba.getchannel("A"))
        return background
    return img.convert("RGB")


# ── 5 · Metadata ─────────────────────────────────────────────────────────────
def _strip_metadata(img: Image.Image) -> Image.Image:
    """Keep only the pixels, drop every hidden field.

    Input:   RGB image that may still carry EXIF / XMP / ICC data
    Output:  new RGB image with identical pixels and no metadata
    Why:     phone photos contain the GPS location of the garden, the date and the phone model.
             We don't need any of it, and it must not end up in logs or the PDF.
    """
    return Image.frombytes("RGB", img.size, img.tobytes())


# ── 6 · Minimum size ─────────────────────────────────────────────────────────
def _check_size(img: Image.Image) -> None:
    """Make sure the photo has enough detail.

    Input:   RGB image
    Output:  nothing (passes silently)
    Why:     in a very small photo (a thumbnail or screenshot) thin branches are only a pixel or
             two wide and can't be found reliably.
    Raises:  PhotoError if the longer side is below parameters.MIN_PHOTO_SIDE.
    """
    if max(img.size) < P.MIN_PHOTO_SIDE:
        raise PhotoError(f"This photo is too small ({img.size[0]}×{img.size[1]}). "
                         "Please upload the original photo from your phone, not a thumbnail or screenshot.")


# ── 7 · Shrink ───────────────────────────────────────────────────────────────
def _shrink(img: Image.Image) -> Image.Image:
    """Shrink large photos for speed and memory.

    Input:   RGB image of any size
    Output:  RGB image whose longer side is at most parameters.MAX_PHOTO_SIDE
    Why:     phone photos are 12–48 megapixels; the tree finder and the skeleton step don't
             need that much and would be slow. Both sides shrink by the same factor, so the shape
             and every ratio and angle stay the same. Smaller photos are left as they are.
    """
    if max(img.size) <= P.MAX_PHOTO_SIDE:
        return img
    shrunk = img.copy()
    shrunk.thumbnail((P.MAX_PHOTO_SIDE, P.MAX_PHOTO_SIDE), Image.Resampling.LANCZOS)
    return shrunk


# ── 8 · Log line ─────────────────────────────────────────────────────────────
def _describe(original_size: tuple[int, int], fmt: str, img: Image.Image) -> str:
    """One line for main.py's log.

    Input:   size before shrinking (after turning upright), format, final image
    Output:  e.g. "4032×3024 HEIF → 3000×2250" or "1200×900 JPEG (kept size)"
    """
    before = f"{original_size[0]}×{original_size[1]} {fmt}"
    if original_size == img.size:
        return f"{before} (kept size)"
    return f"{before} → {img.size[0]}×{img.size[1]}"

"""Step 2 · Prepare photo: bytes or file → clean RGB image.

Job:     open the photo, fix phone rotation (EXIF), convert to RGB, resize so the longer side
         is at most parameters.MAX_PHOTO_SIDE.
Output:  PIL.Image
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image


def prepare(photo: Path | bytes) -> Image.Image:
    raise NotImplementedError("photo_prep.prepare: open, fix EXIF rotation, RGB, resize")

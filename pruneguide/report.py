"""Step 11 · Build PDF: the saved plan.

Job:     page 1: tree type, date, season result, bare photo + coloured photo, summary;
         page 2+: one entry per numbered branch (why, why yellow, check → action, how to cut, sources),
         dead-wood tip, big-branch method, all sources. Uses fpdf2.
Output:  path of the PDF file
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from PIL import Image


def build_pdf(image: Image.Image, result: Any, out_dir: Path) -> Path:
    raise NotImplementedError("report.build_pdf: fpdf2 plan with photos and per-branch entries")

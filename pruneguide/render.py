"""Step 10 · Draw plan: coloured branches on the photo.

plan_image():   Pillow image (for main.py logs and the PDF): coloured lines, numbers, reason icons, ✂ marks
plan_figure():  Plotly figure for the app: same drawing + hover text + Original / Plan button
"""
from __future__ import annotations

from typing import Any

from PIL import Image

from .models import BranchDecision, Explanation, TreeParts


def plan_image(image: Image.Image, parts: TreeParts, decisions: list[BranchDecision]) -> Image.Image:
    raise NotImplementedError("render.plan_image: draw colours, numbers, icons, cut marks")


def plan_figure(image: Image.Image, parts: TreeParts, decisions: list[BranchDecision],
                explanations: list[Explanation]) -> Any:
    raise NotImplementedError("render.plan_figure: Plotly overlay with hover + Original/Plan")

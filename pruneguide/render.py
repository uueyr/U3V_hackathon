"""Step 10 · Draw plan: coloured branches on the photo.

plan_image():   Pillow image (for main.py logs and the PDF): 🔴 🟡 🟢 thick lines, ✂ marks, numbers, legend;
                with the mask also red paint on wood without a branch, and thick branches followed on
plan_figure():  Plotly figure for the app: same drawing + hover text + Original / Plan button (not built)
"""
from __future__ import annotations

from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from . import parameters as P
from . import texts, thin_growth
from .models import BranchDecision, Explanation, TreeParts

RGB = {"red": (225, 30, 30), "yellow": (245, 175, 0), "green": (30, 160, 70)}


def plan_image(image: Image.Image, parts: TreeParts, decisions: list[BranchDecision],
               mask: np.ndarray | None = None) -> Image.Image:
    """The plan on the photo, same size as the photo.

    Input:   prepared photo, TreeParts, one decision per branch, optionally the tree mask
    Output:  RGB image: thick lines, green kept, yellow "be careful", red cut with ✂ mark; yellow and red
             are numbered; with a mask, wood without a branch is painted red (thin_growth.py); legend on top
    """
    plan = Image.blend(image.convert("RGB"), Image.new("RGB", image.size, "white"), 0.25)
    unit = max(image.size) / 800
    by_id = {d.branch_id: d for d in decisions}
    continuations: list = []
    if mask is not None and P.PAINT_UNMARKED_RED:                               # paint goes under the lines
        red, continuations = thin_growth.cut_area(mask, parts)
        pixels = np.asarray(plan).copy()
        pixels[red] = (0.15 * pixels[red] + 0.85 * np.array(RGB["red"])).astype(np.uint8)
        plan = Image.fromarray(pixels)
    draw = ImageDraw.Draw(plan)
    for line in continuations:                                                  # a thick branch growing on
        draw.line(line, fill=RGB["green"], width=max(3, round(6 * unit)), joint="curve")
    for colour, width in (("green", 6.0), ("yellow", 7.0), ("red", 8.0)):       # red drawn last, on top
        for b in parts.branches:
            d = by_id.get(b.id)
            if d is None or d.colour != colour or b.role == "twig":
                continue
            for line in (b.shoots if b.role == "shoot_group" else [b.points]):
                draw.line(line, fill=RGB[colour], width=max(2, round(width * unit)), joint="curve")

    font = ImageFont.load_default(size=max(11, round(11 * unit)))
    for b in parts.branches:
        d = by_id.get(b.id)
        if d is None or d.colour == "green" or d.cut_point_px is None:
            continue
        x, y = d.cut_point_px
        r = max(3, round((7 if d.colour == "red" else 4) * unit))
        if d.colour == "red":                                                   # cut mark: ✕ in a circle
            draw.ellipse([x - r, y - r, x + r, y + r], fill="white", outline=RGB["red"], width=max(1, round(1.5 * unit)))
            draw.line([x - r / 2, y - r / 2, x + r / 2, y + r / 2], fill=RGB["red"], width=max(1, round(1.5 * unit)))
            draw.line([x - r / 2, y + r / 2, x + r / 2, y - r / 2], fill=RGB["red"], width=max(1, round(1.5 * unit)))
        draw.text((x + r + 2, y - r), str(b.id), fill="black", font=font, stroke_width=2, stroke_fill="white")

    x = y = round(8 * unit)
    for colour in ("red", "yellow", "green"):
        label = f"{texts.COLOUR_LABEL[colour]}: {sum(d.colour == colour for d in decisions)}"
        draw.rectangle([x, y, x + 12 * unit, y + 12 * unit], fill=RGB[colour])
        draw.text((x + 17 * unit, y), label, fill="black", font=font, stroke_width=2, stroke_fill="white")
        y += round(18 * unit)
    return plan


def plan_figure(image: Image.Image, parts: TreeParts, decisions: list[BranchDecision],
                explanations: list[Explanation]) -> Any:
    raise NotImplementedError("render.plan_figure: Plotly overlay with hover + Original/Plan")

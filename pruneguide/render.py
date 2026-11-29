"""Step 10 · Draw plan: coloured branches on the photo.

plan_image():   Pillow image (for main.py logs and the PDF): 🔴 🟡 🟢 lines, ✂ marks, numbers, legend
plan_figure():  Plotly figure for the app: same drawing + hover text + Original / Plan button (not built)
"""
from __future__ import annotations

from typing import Any

from PIL import Image, ImageDraw, ImageFont

from . import texts
from .models import BranchDecision, Explanation, TreeParts

RGB = {"red": (225, 30, 30), "yellow": (245, 175, 0), "green": (30, 160, 70)}


def plan_image(image: Image.Image, parts: TreeParts, decisions: list[BranchDecision]) -> Image.Image:
    """The plan on the photo, same size as the photo.

    Input:   prepared photo, TreeParts, one decision per branch
    Output:  RGB image: kept branches green (thin), "be careful" yellow, cut red (thick) with ✂ mark;
             yellow and red are numbered; a legend with the counts at the top
    """
    plan = Image.blend(image.convert("RGB"), Image.new("RGB", image.size, "white"), 0.25)
    draw = ImageDraw.Draw(plan)
    unit = max(image.size) / 800
    by_id = {d.branch_id: d for d in decisions}
    for colour, width in (("green", 2.2), ("yellow", 3.2), ("red", 4.5)):       # red drawn last, on top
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
        r = max(3, round((5 if d.colour == "red" else 3) * unit))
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

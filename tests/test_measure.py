"""Step 5 · measure.py: tree mask → TreeParts.  (not built yet: spec tests)"""
from __future__ import annotations

import numpy as np
from conftest import not_built
from PIL import Image, ImageDraw

from pruneguide import measure
from pruneguide.models import TreeMask


def y_tree_mask(tilt_px: int = 0) -> TreeMask:
    """A 'Y' tree: vertical trunk, one branch at ~45° left, one at ~45° right, one straight up."""
    img = Image.new("L", (800, 1000), 0)
    d = ImageDraw.Draw(img)
    base, fork = (400 + tilt_px, 950), (400, 550)
    d.line([base, fork], fill=255, width=40)
    for end in [(150, 300), (650, 300), (400, 150)]:
        d.line([fork, end], fill=255, width=14)
    mask = np.array(img) > 0
    return TreeMask(mask=mask, image=img, tree_share=float(mask.mean()), leaf_score=0.0, method="test")


@not_built
def test_finds_one_trunk_and_the_branches():
    parts = measure.build_tree_parts(y_tree_mask(), Image.new("RGB", (800, 1000)))
    roles = [b.role for b in parts.branches]
    assert roles.count("trunk") == 1
    assert len([r for r in roles if r != "twig"]) >= 3


@not_built
def test_measurements_are_relative():
    parts = measure.build_tree_parts(y_tree_mask(), Image.new("RGB", (800, 1000)))
    for b in parts.branches:
        assert 0 < b.length <= 1
        assert 0 < b.thickness <= 1.5
    trunk = next(b for b in parts.branches if b.role == "trunk")
    assert abs(trunk.thickness - 1.0) < 1e-6           # thickness is relative to the trunk


@not_built
def test_angles_are_measured_from_vertical():
    parts = measure.build_tree_parts(y_tree_mask(), Image.new("RGB", (800, 1000)))
    angles = sorted(round(b.angle_from_vertical) for b in parts.branches if b.role != "trunk")
    assert any(a < 10 for a in angles)                  # the one going straight up
    assert any(35 < a < 60 for a in angles)             # the ~45° ones


@not_built
def test_small_phone_tilt_is_corrected():
    straight = measure.build_tree_parts(y_tree_mask(0), Image.new("RGB", (800, 1000)))
    tilted = measure.build_tree_parts(y_tree_mask(25), Image.new("RGB", (800, 1000)))   # trunk leans ~3.6°
    up = lambda parts: min(b.angle_from_vertical for b in parts.branches if b.role != "trunk")
    assert abs(up(straight) - up(tilted)) < 2


@not_built
def test_same_tree_bigger_photo_gives_the_same_ratios():
    small = measure.build_tree_parts(y_tree_mask(), Image.new("RGB", (800, 1000)))
    big_img = Image.fromarray(y_tree_mask().mask.astype("uint8") * 255).resize((1600, 2000))
    big_mask = np.array(big_img) > 0
    big = measure.build_tree_parts(TreeMask(big_mask, big_img, float(big_mask.mean()), 0.0, "test"),
                                   Image.new("RGB", (1600, 2000)))
    longest = lambda parts: max(b.length for b in parts.branches if b.role != "trunk")
    assert abs(longest(small) - longest(big)) < 0.03

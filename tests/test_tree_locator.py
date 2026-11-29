"""Step 3 · tree_locator.py: which tree is ours, trunk points, foliage.

Qwen (Ollama) is replaced by a stand-in here, so the tests are fast and don't need Ollama running.
SegFormer runs for real on a real photo.
"""
from __future__ import annotations

import numpy as np

from pruneguide import parameters as P
from pruneguide import tree_locator


def tree_shape(h=400, w=300, trunk_x=150, bottom=380):
    """A trunk (vertical bar) with a round crown on top."""
    shape = np.zeros((h, w), bool)
    shape[200:bottom, trunk_x - 8: trunk_x + 8] = True
    yy, xx = np.ogrid[:h, :w]
    shape |= (yy - 130) ** 2 + (xx - trunk_x) ** 2 < 90 ** 2
    return shape


# ── trunk points ─────────────────────────────────────────────────────────────
def test_trunk_points_lie_on_the_trunk_lowest_first():
    points = tree_locator._trunk_points(tree_shape())
    assert len(points) == P.TRUNK_POINTS
    assert all(142 <= x <= 158 for x, _ in points)                 # inside the trunk bar
    ys = [y for _, y in points]
    assert ys == sorted(ys, reverse=True)                          # lowest (largest y) first


def test_trunk_points_follow_the_trunk_not_a_wider_neighbour():
    shape = tree_shape()
    shape[330:380, 10:60] = True                                   # a bush at the same height
    assert all(142 <= x <= 158 for x, _ in tree_locator._trunk_points(shape)[1:])


# ── which shape ──────────────────────────────────────────────────────────────
def test_qwen_point_picks_the_nearest_shape():
    left, right = tree_shape(trunk_x=70, w=400), tree_shape(trunk_x=320, w=400)
    left[:, 200:], right[:, :200] = False, False
    assert tree_locator._pick_shape([left, right], (310, 370)) is right
    assert tree_locator._pick_shape([left, right], (60, 370)) is left


def test_without_qwen_the_lowest_reaching_shape_wins():
    low, high = tree_shape(bottom=390), tree_shape(bottom=300)
    assert tree_locator._pick_shape([high, low], None) is low


# ── the whole step (real SegFormer, Qwen replaced) ───────────────────────────
def test_finds_the_tree_without_qwen(real_photo, monkeypatch):
    monkeypatch.setattr(tree_locator, "_ask_vlm", lambda image: (None, None, 0.0))
    spot = tree_locator.locate(real_photo)
    assert spot.tree_found and spot.method == "segformer" and spot.foliage is None
    w, h = real_photo.size
    assert all(y > h * P.TRUNK_BASE_MIN_Y for _, y in spot.trunk_points)   # trunk in the lower half
    assert all(spot.shape[y, x] for x, y in spot.trunk_points)


def test_uses_qwens_foliage_label(real_photo, monkeypatch):
    answer = {"tree_found": True, "trunk_point": (240, 590), "foliage": "in_bloom"}
    monkeypatch.setattr(tree_locator, "_ask_vlm", lambda image: (answer, "{}", 1.0))
    spot = tree_locator.locate(real_photo)
    assert spot.foliage == "in_bloom" and spot.method == "qwen+segformer"


def test_qwen_saying_no_tree_means_no_tree(real_photo, monkeypatch):
    monkeypatch.setattr(tree_locator, "_ask_vlm", lambda image: ({"tree_found": False}, "{}", 1.0))
    spot = tree_locator.locate(real_photo)
    assert not spot.tree_found and spot.trunk_points == []


def test_unknown_foliage_label_counts_as_not_checked(real_photo, monkeypatch):
    answer = {"tree_found": True, "trunk_point": None, "foliage": "autumn colours"}
    monkeypatch.setattr(tree_locator, "_ask_vlm", lambda image: (answer, "{}", 1.0))
    assert tree_locator.locate(real_photo).foliage is None


def test_ollama_not_running_gives_no_answer_instead_of_an_error(real_photo, monkeypatch):
    monkeypatch.setattr(P, "VLM_URL", "http://127.0.0.1:9/api/generate")     # nothing listens there
    answer, raw, _ = tree_locator._ask_vlm(real_photo)
    assert answer is None and raw is None

"""Step 5 · measure.py: tree mask → TreeParts.  (centre lines, branches, roles, shoot groups)."""
from __future__ import annotations

import cv2
import numpy as np
from PIL import Image, ImageDraw

from pruneguide import measure
from pruneguide.models import ShootGroup, TreeMask


def y_tree_mask(tilt_deg: float = 0) -> TreeMask:
    """A 'Y' tree: vertical trunk, one branch at ~45° left, one at ~45° right, one straight up."""
    img = Image.new("L", (800, 1000), 0)
    d = ImageDraw.Draw(img)
    base, fork = (400, 950), (400, 550)
    d.line([base, fork], fill=255, width=40)
    for end in [(150, 300), (650, 300), (400, 150)]:
        d.line([fork, end], fill=255, width=14)
    if tilt_deg:                                        # a tilted phone tilts the whole tree
        img = img.rotate(-tilt_deg, center=(400, 950), resample=Image.NEAREST)
    mask = np.array(img) > 0
    return TreeMask(mask=mask, area=mask, structure=mask, shoot_groups=[], image=img, tree_share=float(mask.mean()), trunk_base=(400, 940),
                    kept_share=1.0, cleaned=True, issues=[], method="test")


def test_finds_one_trunk_and_the_branches():
    parts = measure.build_tree_parts(y_tree_mask(), Image.new("RGB", (800, 1000)))
    roles = [b.role for b in parts.branches]
    assert roles.count("trunk") == 1
    assert len([r for r in roles if r != "twig"]) >= 3


def test_measurements_are_relative():
    parts = measure.build_tree_parts(y_tree_mask(), Image.new("RGB", (800, 1000)))
    for b in parts.branches:
        assert 0 < b.length <= 1
        assert 0 < b.thickness <= 1.5
    trunk = next(b for b in parts.branches if b.role == "trunk")
    assert abs(trunk.thickness - 1.0) < 1e-6           # thickness is relative to the trunk


def test_angles_are_measured_from_vertical():
    parts = measure.build_tree_parts(y_tree_mask(), Image.new("RGB", (800, 1000)))
    angles = sorted(round(b.angle_from_vertical) for b in parts.branches if b.role != "trunk")
    assert any(a < 10 for a in angles)                  # the one going straight up
    assert any(35 < a < 60 for a in angles)             # the ~45° ones


def test_small_phone_tilt_is_corrected():
    straight = measure.build_tree_parts(y_tree_mask(0), Image.new("RGB", (800, 1000)))
    tilted = measure.build_tree_parts(y_tree_mask(3.6), Image.new("RGB", (800, 1000)))   # phone tilted 3.6°
    up = lambda parts: min(b.angle_from_vertical for b in parts.branches if b.role != "trunk")
    assert abs(up(straight) - up(tilted)) < 2


def test_same_tree_bigger_photo_gives_the_same_ratios():
    small = measure.build_tree_parts(y_tree_mask(), Image.new("RGB", (800, 1000)))
    big_img = Image.fromarray(y_tree_mask().mask.astype("uint8") * 255).resize((1600, 2000))
    big_mask = np.array(big_img) > 0
    big = measure.build_tree_parts(TreeMask(big_mask, big_mask, big_mask, [], big_img, float(big_mask.mean()), (800, 1880),
                                            1.0, True, [], "test"),
                                   Image.new("RGB", (1600, 2000)))
    longest = lambda parts: max(b.length for b in parts.branches if b.role != "trunk")
    assert abs(longest(small) - longest(big)) < 0.03


def test_many_short_shoots_at_one_spot_become_one_chunk_and_long_thin_branches_keep_a_line():
    mask = y_tree_mask()
    img = mask.image.copy()
    d = ImageDraw.Draw(img)
    for y, side in [(300, -1), (310, 1), (325, -1), (335, 1), (345, -1)]:      # five short shoots, one spot
        d.line([(400, y), (400 + 50 * side, y - 35)], fill=255, width=4)
    d.line([(280, 430), (270, 200)], fill=255, width=4)                        # one long thin branch
    mask.mask = mask.area = np.array(img) > 0
    parts = measure.build_tree_parts(mask, Image.new("RGB", (800, 1000)))
    chunks = [b for b in parts.branches if b.role == "shoot_group"]
    assert len(chunks) == 1 and len(chunks[0].shoots) >= 4
    assert any(b.role != "shoot_group" and min(y for _, y in b.points) < 230 and min(x for x, _ in b.points) < 290
               for b in parts.branches)                                        # the thin branch has a line


def test_crossing_branches_get_lower_confidence_and_one_parent_each():
    mask = y_tree_mask()
    img = mask.image.copy()
    ImageDraw.Draw(img).line([(250, 400), (520, 250)], fill=255, width=14)   # crosses the upright branch
    mask.structure = mask.mask = mask.area = np.array(img) > 0
    parts = measure.build_tree_parts(mask, Image.new("RGB", (800, 1000)))
    assert all(b.parent_id is None or b.parent_id < b.id for b in parts.branches)
    assert any(b.confidence < 1 for b in parts.branches)



def test_at_most_two_cut_points_per_branch_and_no_patch_is_lost():
    from conftest import make_group

    from pruneguide import parameters as P
    chunks = [make_group(i, 1, (100 + 10 * i, 500), (100 + 10 * i, 450), area_share=0.01) for i in range(9)]
    chunks += [make_group(20, 2, (600, 500), (650, 450), area_share=0.01)]
    out = measure._per_branch(chunks, height_px=1000)
    assert sum(c.parent_id == 1 for c in out) == P.MAX_CHUNKS_PER_BRANCH and sum(c.parent_id == 2 for c in out) == 1
    assert sum(len(c.patches) for c in out) == 10
    assert abs(sum(c.area_share for c in out) - 0.10) < 1e-6


def off_mask_share(mask, parts, slack=3):
    """Share of all line length that is more than `slack` pixels away from the mask."""
    near = cv2.dilate(mask.astype(np.uint8), np.ones((2 * slack + 1,) * 2, np.uint8)) > 0
    total = off = 0
    for b in parts.branches:
        for line in (b.shoots if b.role == "shoot_group" else [b.points]):
            for p, q in zip(line, line[1:]):
                for t in np.linspace(0, 1, max(2, int(np.hypot(q[0] - p[0], q[1] - p[1])))):
                    x, y = round(p[0] + (q[0] - p[0]) * t), round(p[1] + (q[1] - p[1]) * t)
                    total += 1
                    off += not near[y, x]
    return off / max(1, total)


def test_every_line_stays_on_the_mask_drawn_tree():
    mask = y_tree_mask()
    parts = measure.build_tree_parts(mask, Image.new("RGB", (800, 1000)))
    assert off_mask_share(mask.mask, parts) < 0.01


def test_every_line_stays_on_the_mask_real_tree(real_photo):
    from conftest import make_spot

    from pruneguide import tree_outline
    mask = tree_outline.outline(real_photo, make_spot())
    parts = measure.build_tree_parts(mask, real_photo)
    assert parts.branches and off_mask_share(mask.mask, parts) < 0.01


def test_long_branches_from_the_trunk_are_main_limbs():
    parts = measure.build_tree_parts(y_tree_mask(), Image.new("RGB", (800, 1000)))
    side = [b for b in parts.branches if b.role != "trunk" and b.angle_from_vertical > 30]
    assert len(side) == 2 and all(b.role == "scaffold" for b in side)


def test_a_few_tiny_shoots_are_not_branches_of_their_own():
    mask = y_tree_mask()
    img = mask.image.copy()
    d = ImageDraw.Draw(img)
    d.line([(400, 300), (445, 275)], fill=255, width=4)                        # two tiny shoots: no chunk
    d.line([(400, 400), (355, 375)], fill=255, width=4)
    mask.mask = mask.area = np.array(img) > 0
    parts = measure.build_tree_parts(mask, Image.new("RGB", (800, 1000)))
    assert not [b for b in parts.branches if b.role in ("side", "twig") and b.length < 0.075]

"""Step 9 · render.py: draw the plan.  (plan picture)"""
from __future__ import annotations

from PIL import Image

from pruneguide import render
from pruneguide.models import BranchDecision


def test_plan_image_has_the_photo_size(tree_parts):
    photo = Image.new("RGB", tree_parts.image_size, (125, 175, 235))
    decisions = [BranchDecision(branch_id=b.id, colour="green", rule_id="NONE", cut_certainty=0.0,
                                reason_short="") for b in tree_parts.branches]
    plan = render.plan_image(photo, tree_parts, decisions)
    assert plan.size == photo.size and plan.mode == "RGB"


def test_plan_image_draws_something(tree_parts):
    photo = Image.new("RGB", tree_parts.image_size, (125, 175, 235))
    decisions = [BranchDecision(branch_id=b.id, colour="red", rule_id="R", cut_certainty=0.9,
                                reason_short="") for b in tree_parts.branches]
    plan = render.plan_image(photo, tree_parts, decisions)
    assert plan.tobytes() != photo.tobytes()


def y_mask_parts():
    """A trunk and a leader that stops halfway; the mask goes on straight, and has a loose side stub."""
    import cv2
    import numpy as np
    from conftest import make_branch, make_tree_parts

    mask = np.zeros((1200, 1000), np.uint8)
    cv2.line(mask, (500, 1150), (500, 650), 1, 40)
    cv2.line(mask, (500, 650), (500, 200), 1, 16)                # the leader's wood, up to y = 200
    cv2.line(mask, (500, 500), (700, 480), 1, 8)                 # a shoot nobody detected
    parts = make_tree_parts([make_branch(0, "trunk", None, (500, 1150), (500, 650), 40),
                             make_branch(1, "leader", 0, (500, 650), (500, 420), 16)])   # detected only to 420
    return mask.astype(bool), parts


def test_wood_continuing_a_thick_branch_is_kept_and_other_wood_is_painted_red():
    from pruneguide import thin_growth

    mask, parts = y_mask_parts()
    red, continuations = thin_growth.cut_area(mask, parts)
    assert continuations and min(y for _, y in continuations[0]) < 260      # followed to the top
    assert not red[300, 500] and red[483, 660]                             # continuation kept, stub red
    assert not red[900, 500]                                               # never below the crown


def test_the_extension_does_not_turn_a_corner():
    import cv2
    import numpy as np

    from pruneguide import thin_growth

    mask = np.zeros((600, 600), np.uint8)
    cv2.line(mask, (300, 500), (300, 300), 1, 12)
    cv2.line(mask, (300, 300), (500, 300), 1, 12)                # turns right
    more = thin_growth.extend(mask.astype(bool), [(300, 500), (300, 320)], 500)
    assert not any(x > 340 for x, _ in more)

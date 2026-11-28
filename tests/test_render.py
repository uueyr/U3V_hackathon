"""Step 9 · render.py: draw the plan.  (not built yet: spec tests)"""
from __future__ import annotations

from conftest import not_built
from PIL import Image

from pruneguide import render
from pruneguide.models import BranchDecision


@not_built
def test_plan_image_has_the_photo_size(tree_parts):
    photo = Image.new("RGB", tree_parts.image_size, (125, 175, 235))
    decisions = [BranchDecision(branch_id=b.id, colour="green", rule_id="NONE", cut_certainty=0.0,
                                reason_short="") for b in tree_parts.branches]
    plan = render.plan_image(photo, tree_parts, decisions)
    assert plan.size == photo.size and plan.mode == "RGB"


@not_built
def test_plan_image_draws_something(tree_parts):
    photo = Image.new("RGB", tree_parts.image_size, (125, 175, 235))
    decisions = [BranchDecision(branch_id=b.id, colour="red", rule_id="R", cut_certainty=0.9,
                                reason_short="") for b in tree_parts.branches]
    plan = render.plan_image(photo, tree_parts, decisions)
    assert plan.tobytes() != photo.tobytes()

"""Step 9 · render.py: draw the plan.  (plan picture)"""
from __future__ import annotations

from PIL import Image

from backend import render
from backend.models import BranchDecision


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


def test_the_legend_has_no_numbers_and_names_wood_that_was_not_checked(tree_parts):
    from backend import texts

    assert texts.NOT_CHECKED_LABEL == "Not checked"
    photo = Image.new("RGB", tree_parts.image_size, (125, 175, 235))
    one = [BranchDecision(branch_id=5, colour="red", rule_id="R", cut_certainty=0.9, reason_short="")]
    two = one + [BranchDecision(branch_id=99, colour="red", rule_id="R", cut_certainty=0.9, reason_short="")]
    legend = lambda ds: render.plan_image(photo, tree_parts, ds).crop((0, 0, 200, 110)).tobytes()
    assert legend(one) == legend(two)                       # counts would make these differ


def test_nothing_above_the_height_limit_is_drawn_as_kept(tree_parts):
    from backend import rules

    decisions = rules.colour_branches(tree_parts)
    rules.limit_height(decisions, tree_parts, 400)
    photo = Image.new("RGB", tree_parts.image_size, (125, 175, 235))
    plan = render.plan_image(photo, tree_parts, decisions, limit_y=400)
    red, green, blue = plan.getpixel((505, 250))            # on the leader, above the line
    assert red > 200 and green > 120 and blue < 100         # yellow, not green

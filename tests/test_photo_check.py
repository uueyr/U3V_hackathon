"""Step 6 · photo_check.py: clutter (clean · some · too much) + quality check (retake?)."""
from __future__ import annotations

from conftest import make_tree_parts, sample_branches

from pruneguide import parameters as P
from pruneguide import photo_check


def test_clean_photo_goes_ahead():
    verdict = photo_check.check(make_tree_parts())
    assert verdict.label == "ok" and not verdict.stop


def test_some_clutter_goes_ahead_with_lower_confidence():
    verdict = photo_check.check(make_tree_parts(clutter=(P.CLUTTER_CLEAN + P.CLUTTER_MAX) / 2))
    assert verdict.label == "some_clutter" and not verdict.stop
    assert verdict.confidence_factor == P.CLUTTERED_CONFIDENCE


def test_busy_background_stops():
    verdict = photo_check.check(make_tree_parts(clutter=P.CLUTTER_MAX + 0.1))
    assert verdict.stop and verdict.status == "too_cluttered"


def test_quality_issues_ask_for_a_retake_in_plain_words():
    verdict = photo_check.check(make_tree_parts(issues=["no_trunk_base"]))
    assert verdict.stop and verdict.status == "retake"
    assert "bottom of the trunk" in verdict.message


def test_touching_the_edge_only_warns():
    verdict = photo_check.check(make_tree_parts(issues=["touches_edge"]))
    assert not verdict.stop and verdict.label == "ok" and verdict.confidence_factor == 1.0
    assert "touches the edge" in verdict.message and "retaking" in verdict.message


def test_edge_warning_is_kept_next_to_other_messages():
    verdict = photo_check.check(make_tree_parts(clutter=(P.CLUTTER_CLEAN + P.CLUTTER_MAX) / 2, issues=["touches_edge"]))
    assert verdict.label == "some_clutter" and "touches the edge" in verdict.message


def test_a_dense_crown_is_not_refused_for_too_few_branches():
    verdict = photo_check.check(make_tree_parts(branches=sample_branches()[:2], issues=["dense_crown"]))
    assert not verdict.stop and "dense" in verdict.message


def test_too_few_branches_ask_for_a_retake():
    verdict = photo_check.check(make_tree_parts(branches=sample_branches()[:2]))
    assert verdict.status == "retake"
    assert "too few branches" in verdict.message

"""Step 4 · leaf_check.py: bare · partly leafy (try, less certain) · too leafy (stop)."""
from __future__ import annotations

from pruneguide import leaf_check
from pruneguide import parameters as P


def test_bare_tree_goes_ahead(apple_winter):
    verdict = leaf_check.check(0.0, apple_winter)
    assert verdict.label == "bare" and not verdict.stop and verdict.confidence_factor == 1.0


def test_partly_leafy_goes_ahead_with_lower_confidence(apple_winter):
    score = (P.LEAF_SHARE_BARE + P.LEAF_SHARE_MAX) / 2
    verdict = leaf_check.check(score, apple_winter)
    assert verdict.label == "partly_leafy" and not verdict.stop
    assert verdict.confidence_factor == P.PARTLY_LEAFY_CONFIDENCE
    assert verdict.message


def test_too_leafy_stops_and_says_when_to_come_back(apple_winter):
    verdict = leaf_check.check(P.LEAF_SHARE_MAX + 0.1, apple_winter)
    assert verdict.stop and verdict.status == "too_leafy"
    assert "January–March" in verdict.message


def test_limits_are_inclusive_on_the_safe_side(apple_winter):
    assert not leaf_check.check(P.LEAF_SHARE_MAX, apple_winter).stop      # exactly at the limit: still try

"""Step 4 · leaf_check.py: no tree / leafy / in bloom → stop · partly leafy / not checked → go, less certain · bare → go."""
from __future__ import annotations

from conftest import make_spot

from backend import leaf_check
from backend import parameters as P


def test_bare_tree_goes_ahead(apple_winter):
    verdict = leaf_check.check(make_spot("bare"), apple_winter)
    assert verdict.label == "bare" and not verdict.stop and verdict.confidence_factor == 1.0


def test_partly_leafy_goes_ahead_with_lower_confidence(apple_winter):
    verdict = leaf_check.check(make_spot("partly_leafy"), apple_winter)
    assert not verdict.stop and verdict.confidence_factor == P.PARTLY_LEAFY_CONFIDENCE and verdict.message


def test_leafy_stops_and_says_when_to_come_back(apple_winter):
    verdict = leaf_check.check(make_spot("leafy"), apple_winter)
    assert verdict.stop and verdict.status == "too_leafy"
    assert "January–March" in verdict.message


def test_in_bloom_stops_with_its_own_message(apple_winter):
    verdict = leaf_check.check(make_spot("in_bloom"), apple_winter)
    assert verdict.stop and "bloom" in verdict.message


def test_not_checked_goes_ahead_less_certain(apple_winter):
    verdict = leaf_check.check(make_spot(None), apple_winter)
    assert not verdict.stop and verdict.label == "unchecked"
    assert verdict.confidence_factor == P.UNCHECKED_CONFIDENCE


def test_no_tree_stops(apple_winter):
    verdict = leaf_check.check(make_spot(tree_found=False), apple_winter)
    assert verdict.stop and verdict.status == "no_tree"


def test_a_leafy_tree_of_unspecified_type_gets_no_months():
    from datetime import date

    from backend import timing
    verdict = leaf_check.check(make_spot("leafy"), timing.check("unspecified", date(2026, 2, 15)))
    assert verdict.stop and "Best time" not in verdict.message

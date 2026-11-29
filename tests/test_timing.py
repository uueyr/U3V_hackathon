"""Step 1 · timing.py: is today a good time to prune this tree type?"""
from __future__ import annotations

from datetime import date

import pytest

from backend import timing


def test_every_tree_type_has_a_pruning_window():
    for tree in timing.tree_types():
        assert timing.load_windows()[tree], tree


def test_apple_in_winter_is_right_season():
    result = timing.check("apple", date(2026, 2, 15))
    assert result.current_season == "winter"
    assert result.right_season
    assert result.warning is None


def test_apple_in_autumn_gives_a_warning_with_the_right_months():
    result = timing.check("apple", date(2026, 11, 28))
    assert not result.right_season
    assert "Don't cut now" in result.warning
    assert "January–March" in result.warning


def test_sweet_cherry_can_be_pruned_in_summer():
    assert timing.check("cherry", date(2026, 8, 10)).right_season


def test_tree_type_is_case_insensitive():
    assert timing.check("  Apple ", date(2026, 2, 15)).tree_type == "apple"


def test_unknown_tree_type_lists_the_known_ones():
    with pytest.raises(ValueError, match="apple"):
        timing.check("banana", date(2026, 2, 15))


@pytest.mark.parametrize("month, season", [(1, "winter"), (4, "spring"), (7, "summer"), (10, "autumn"), (12, "winter")])
def test_season_from_month(month, season):
    assert timing.season_of(date(2026, month, 1)) == season


def test_an_unspecified_tree_has_no_dates_and_no_warning():
    result = timing.check("unspecified", date(2026, 11, 28))
    assert result.windows == [] and result.warning is None

"""main.py: the pipeline runs every step in order and stops with a reason."""
from __future__ import annotations

from datetime import date

import pytest
from conftest import REAL_PHOTO, not_built

import main
from pruneguide import tree_locator


@pytest.fixture
def photo(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "ROOT", tmp_path)          # keep test runs out of the real logs/
    answer = {"tree_found": True, "trunk_point": (240, 590), "foliage": "bare"}
    monkeypatch.setattr(tree_locator, "_ask_vlm", lambda image: (answer, "{}", 0.0))   # no Ollama needed
    return REAL_PHOTO


def test_runs_until_the_first_step_that_is_not_built(photo):
    """Steps 1–8 work today; the run must stop at step 9 (explain.py) with NotImplementedError."""
    try:
        main.analyse_photo(photo, "apple", today=date(2026, 2, 15))
    except NotImplementedError as e:
        assert "explain" in str(e)
    else:
        pytest.skip("explain.py is built now: the full-run test below covers the pipeline")


def test_leafy_photo_stops_before_the_outline(photo, monkeypatch):
    answer = {"tree_found": True, "trunk_point": (240, 590), "foliage": "leafy"}
    monkeypatch.setattr(tree_locator, "_ask_vlm", lambda image: (answer, "{}", 0.0))
    result = main.analyse_photo(photo, "apple", today=date(2026, 2, 15))
    assert result.status == "too_leafy" and result.mask is None


@not_built
def test_full_run_returns_a_plan(photo):
    result = main.analyse_photo(photo, "apple", today=date(2026, 2, 15))
    assert result.status == "plan"
    assert result.decisions and result.explanations
    assert (result.run_dir / "tree_parts.json").exists()


@not_built
def test_wrong_season_still_gives_a_plan_with_a_warning(photo):
    result = main.analyse_photo(photo, "apple", today=date(2026, 11, 28))
    assert result.status == "plan"
    assert any("Don't cut now" in m for m in result.messages)

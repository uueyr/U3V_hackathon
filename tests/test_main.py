"""main.py: the pipeline runs every step in order and stops with a reason."""
from __future__ import annotations

from datetime import date

import pytest
from conftest import draw_tree_photo, not_built

import main


@pytest.fixture
def photo(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "ROOT", tmp_path)          # keep test runs out of the real logs/
    path = tmp_path / "tree.jpg"
    draw_tree_photo().save(path)
    return path


def test_runs_until_the_first_step_that_is_not_built(photo):
    """Steps 1–2 work today; the run must stop at step 3 with NotImplementedError."""
    try:
        main.analyse_photo(photo, "apple", today=date(2026, 2, 15))
    except NotImplementedError as e:
        assert "tree_finder" in str(e)
    else:
        pytest.skip("tree_finder is built now: the full-run test below covers the pipeline")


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

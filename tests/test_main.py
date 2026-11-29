"""main.py: the pipeline runs every step in order and stops with a reason.

SegFormer and SAM 2 run for real on an example photo; Qwen (Ollama) is replaced by a stand-in.
"""
from __future__ import annotations

from datetime import date

import pytest
from conftest import example_photo

import main
from backend import tree_locator

WINTER, AUTUMN = date(2026, 2, 15), date(2026, 11, 28)


def stand_in(monkeypatch, foliage="bare"):
    answer = {"tree_found": True, "trunk_point": None, "foliage": foliage}
    monkeypatch.setattr(tree_locator, "_ask_vlm", lambda image: (dict(answer), "{}", 0.0))


@pytest.fixture
def photo(monkeypatch):
    stand_in(monkeypatch)
    return example_photo()


def test_full_run_returns_a_plan_and_writes_nothing_by_itself(photo, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    result = main.analyse_photo(photo, "apple", today=WINTER)
    assert result.status == "plan" and result.decisions and result.plan_image.size == result.photo.size
    assert {d.branch_id for d in result.decisions if d.colour != "green"} == {e.branch_id for e in result.explanations}
    assert result.run_dir is None and not list(tmp_path.iterdir())


def test_results_and_a_pdf_are_written_to_the_folder_asked_for(photo, tmp_path):
    result = main.analyse_photo(photo, "apple", today=WINTER, make_pdf=True, out_dir=tmp_path / "run")
    names = {p.name for p in (tmp_path / "run").iterdir()}
    assert {"mask.png", "tree_parts.json", "decisions.json", "explanations.json", "plan.png",
            "pruning-plan.pdf"} <= names
    assert result.pdf_path.read_bytes()[:4] == b"%PDF"


def test_a_pdf_needs_a_folder(photo):
    with pytest.raises(ValueError):
        main.analyse_photo(photo, "apple", today=WINTER, make_pdf=True)


def test_wrong_season_still_gives_a_plan_with_a_warning(photo):
    result = main.analyse_photo(photo, "apple", today=AUTUMN)
    assert result.status == "plan" and any("Don't cut now" in m for m in result.messages)


def test_an_unspecified_tree_gets_a_plan_without_a_season_warning(photo):
    result = main.analyse_photo(photo, "unspecified", today=AUTUMN)
    assert result.status == "plan" and not any("Don't cut now" in m for m in result.messages)


def test_leafy_photo_stops_before_the_outline(monkeypatch):
    stand_in(monkeypatch, "leafy")
    result = main.analyse_photo(example_photo(), "apple", today=WINTER)
    assert result.status == "too_leafy" and result.mask is None and result.decisions is None


def test_an_unknown_tree_type_is_refused(photo):
    with pytest.raises(ValueError, match="apple"):
        main.analyse_photo(photo, "banana", today=WINTER)

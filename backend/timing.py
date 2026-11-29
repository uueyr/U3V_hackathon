"""Step 1 · Season check: is today a good time to prune this tree type?

Input:   tree type (e.g. "apple") + today's date
Output:  SeasonResult (right season?, all good windows with months and source, warning text)
Reads:   data/fruit_trees_types.csv · parameters.SEASON_BY_MONTH
Never changes branch colours: a wrong season only adds the ⚠️ warning.
"""
from __future__ import annotations

import csv
from datetime import date
from functools import lru_cache
from pathlib import Path

from . import parameters as P
from . import texts
from .models import PruningWindow, SeasonResult

DATA = Path(__file__).resolve().parent.parent / "data" / "fruit_trees_types.csv"
UNSPECIFIED = "unspecified"            # the user doesn't say which tree: no pruning dates, no warning


@lru_cache(maxsize=1)
def load_windows() -> dict[str, list[PruningWindow]]:
    """All pruning windows per tree type, from fruit_trees_types.csv."""
    windows: dict[str, list[PruningWindow]] = {}
    with DATA.open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            windows.setdefault(row["species"].strip().lower(), []).append(PruningWindow(
                season=row["season"], months=row["months"], notes=row["notes"],
                source=row["source"], page=int(row["page"])))
    return windows


def tree_types() -> list[str]:
    """Tree types for the app's dropdown: every type with at least one row."""
    return sorted(load_windows())


def season_of(day: date) -> str:
    return P.SEASON_BY_MONTH[day.month]


def check(tree_type: str, today: date) -> SeasonResult:
    tree = tree_type.strip().lower()
    if tree == UNSPECIFIED:
        return SeasonResult(tree_type=tree, today=today, current_season=season_of(today), right_season=True,
                            windows=[], warning=None, summary="tree type not specified: no pruning dates")
    windows = load_windows().get(tree)
    if not windows:
        raise ValueError(f"unknown tree type '{tree_type}'; known: {', '.join(tree_types())}")
    current = season_of(today)
    right = any(w.season == current for w in windows)
    listed = " or ".join(f"{w.months} ({w.season})" for w in windows)
    warning = None if right else texts.WRONG_SEASON.format(tree=tree, windows=listed)
    summary = f"{current}: {'right season' if right else 'wrong season, best ' + listed}"
    return SeasonResult(tree_type=tree, today=today, current_season=current, right_season=right,
                        windows=windows, warning=warning, summary=summary)

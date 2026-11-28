"""Step 4 · Leaf check: can the branches be seen?

Input:   leaf score from tree_finder.py (0 = bare, 1 = full of leaves) + SeasonResult (for the message)
Output:  PhotoVerdict: bare · partly_leafy (try, less certain) · too_leafy (stop)
Reads:   parameters LEAF_SHARE_BARE, LEAF_SHARE_MAX, PARTLY_LEAFY_CONFIDENCE
"""
from __future__ import annotations

from . import parameters as P
from . import texts
from .models import PhotoVerdict, SeasonResult


def check(leaf_score: float, season: SeasonResult) -> PhotoVerdict:
    if leaf_score > P.LEAF_SHARE_MAX:
        months = " or ".join(w.months for w in season.windows)
        return PhotoVerdict(label="too_leafy", stop=True, status="too_leafy",
                            message=texts.TOO_LEAFY.format(tree=season.tree_type, months=months))
    if leaf_score > P.LEAF_SHARE_BARE:
        return PhotoVerdict(label="partly_leafy", message=texts.PARTLY_LEAFY,
                            confidence_factor=P.PARTLY_LEAFY_CONFIDENCE)
    return PhotoVerdict(label="bare")

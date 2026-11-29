"""Step 4 · Leaf check: is there a tree, and can its branches be seen?

Called once by main.py:   leaves = leaf_check.check(spot, season)

Input:   TreeSpot from tree_locator.py (tree found?, Qwen's foliage label) + SeasonResult (for the message)
Output:  PhotoVerdict:
           no_tree       → stop  "no fruit tree found"
           leafy         → stop  "come back after leaf fall" + this tree's pruning months
           in_bloom      → stop  "the flowers hide the branches" + months
           partly_leafy  → go, confidence × PARTLY_LEAFY_CONFIDENCE, banner
           unchecked     → go, confidence × UNCHECKED_CONFIDENCE, banner (Qwen not reachable)
           bare          → go
Reads:   parameters PARTLY_LEAFY_CONFIDENCE, UNCHECKED_CONFIDENCE
Runs before the outline step, so a leafy photo stops before SAM 2 runs.
"""
from __future__ import annotations

from . import parameters as P
from . import texts
from .models import PhotoVerdict, SeasonResult, TreeSpot


def check(spot: TreeSpot, season: SeasonResult) -> PhotoVerdict:
    months = " or ".join(w.months for w in season.windows)
    if not spot.tree_found:
        return PhotoVerdict(label="no_tree", stop=True, status="no_tree", message=texts.NO_TREE)
    if spot.foliage == "leafy":
        message = texts.TOO_LEAFY.format(tree=season.tree_type, months=months) if season.windows else texts.TOO_LEAFY_NO_TREE
        return PhotoVerdict(label="leafy", stop=True, status="too_leafy", message=message)
    if spot.foliage == "in_bloom":
        message = texts.IN_BLOOM.format(tree=season.tree_type, months=months) if season.windows else texts.IN_BLOOM_NO_TREE
        return PhotoVerdict(label="in_bloom", stop=True, status="too_leafy", message=message)
    if spot.foliage == "partly_leafy":
        return PhotoVerdict(label="partly_leafy", message=texts.PARTLY_LEAFY,
                            confidence_factor=P.PARTLY_LEAFY_CONFIDENCE)
    if spot.foliage is None:
        return PhotoVerdict(label="unchecked", message=texts.LEAVES_UNCHECKED,
                            confidence_factor=P.UNCHECKED_CONFIDENCE)
    return PhotoVerdict(label="bare")

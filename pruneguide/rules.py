"""Step 7 · Colour branches (rules): TreeParts → one BranchDecision per branch.

Job:     structure (protect trunk, leader, main limbs) → branch rules (water sprout, inward, hanging,
         narrow fork) → pair rules (crossing) → borderline actions → cut certainty (lowest factor)
         → colour → one-third / 3-large-cuts limit → cut marks.
Input:   confidence_factor from leaf_check.py × photo_check.py (partly leafy / some clutter)
Output:  list[BranchDecision]
Spec:    docs/rules.md (one card per rule) · all numbers in parameters.py
"""
from __future__ import annotations

from .models import BranchDecision, TreeParts


def colour_branches(parts: TreeParts, confidence_factor: float = 1.0) -> list[BranchDecision]:
    raise NotImplementedError("rules.colour_branches: rules → colour, certainty, reasons, cut marks")

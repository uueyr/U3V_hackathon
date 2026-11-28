"""Step 6 · Clutter + quality check: is the detected tree good enough for a plan?

Input:   TreeParts from measure.py (clutter score, quality issues, branches)
Output:  PhotoVerdict: ok · some_clutter (try, less certain) · too_cluttered (stop) · retake (stop)
Reads:   parameters CLUTTER_CLEAN, CLUTTER_MAX, CLUTTERED_CONFIDENCE, MIN_BRANCHES
"""
from __future__ import annotations

from . import parameters as P
from . import texts
from .models import PhotoVerdict, TreeParts


def check(parts: TreeParts) -> PhotoVerdict:
    if parts.clutter_score > P.CLUTTER_MAX:
        return PhotoVerdict(label="too_cluttered", stop=True, status="too_cluttered",
                            message=texts.TOO_CLUTTERED)
    issues = list(parts.quality_issues)
    if sum(b.role != "twig" for b in parts.branches) < P.MIN_BRANCHES:
        issues.append("too_few_branches")
    if issues:
        readable = "; ".join(texts.QUALITY_ISSUES.get(i, i) for i in dict.fromkeys(issues))
        return PhotoVerdict(label="retake", stop=True, status="retake",
                            message=texts.RETAKE.format(issues=readable))
    if parts.clutter_score > P.CLUTTER_CLEAN:
        return PhotoVerdict(label="some_clutter", message=texts.SOME_CLUTTER,
                            confidence_factor=P.CLUTTERED_CONFIDENCE)
    return PhotoVerdict(label="ok")

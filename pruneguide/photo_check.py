"""Step 7 · Clutter + quality check: is the detected tree good enough for a plan?

Called once by main.py:   quality = photo_check.check(tree_parts)

Input:   TreeParts from measure.py (clutter score, quality issues, branches)
Output:  PhotoVerdict: ok · some_clutter (try, less certain) · too_cluttered (stop) · retake (stop)
         Warnings (texts.WARNING_ISSUES, e.g. the tree touches the edge) never stop the plan:
         the tree is treated as ending at the edge, and the message suggests a retake.
Reads:   parameters CLUTTER_CLEAN, CLUTTER_MAX, CLUTTERED_CONFIDENCE, MIN_BRANCHES
"""
from __future__ import annotations

from . import parameters as P
from . import texts
from .models import PhotoVerdict, TreeParts


def check(parts: TreeParts) -> PhotoVerdict:
    warnings = [texts.WARNING_ISSUES[i] for i in dict.fromkeys(parts.quality_issues) if i in texts.WARNING_ISSUES]
    if parts.clutter_score > P.CLUTTER_MAX:
        return PhotoVerdict(label="too_cluttered", stop=True, status="too_cluttered",
                            message=texts.TOO_CLUTTERED)
    issues = [i for i in parts.quality_issues if i not in texts.WARNING_ISSUES]
    # not for a dense crown: there we filtered the branches out ourselves (limbs only)
    if "dense_crown" not in parts.quality_issues \
            and sum(b.role not in ("twig", "shoot_group") for b in parts.branches) < P.MIN_BRANCHES:
        issues.append("too_few_branches")
    if issues:
        readable = "; ".join(texts.QUALITY_ISSUES.get(i, i) for i in dict.fromkeys(issues))
        return PhotoVerdict(label="retake", stop=True, status="retake",
                            message=texts.RETAKE.format(issues=readable))
    if parts.clutter_score > P.CLUTTER_CLEAN:
        return PhotoVerdict(label="some_clutter", message=" ".join([texts.SOME_CLUTTER, *warnings]),
                            confidence_factor=P.CLUTTERED_CONFIDENCE)
    return PhotoVerdict(label="ok", message=" ".join(warnings) or None)

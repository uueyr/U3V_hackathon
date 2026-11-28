"""Result Checker: 'after' TreeParts vs the plan → checklist and verdict.

Job:     align the after-photo by the trunk, match branches, then check: every red gone, every green
         still there, yellow answers followed, not more than one-third removed.
Output:  VerificationReport (DONE · PARTIAL · PROBLEMS)
"""
from __future__ import annotations

from .models import BranchDecision, TreeParts, VerificationReport


def compare(before: TreeParts, decisions: list[BranchDecision], after: TreeParts) -> VerificationReport:
    raise NotImplementedError("verify.compare: match branches, build checklist, verdict")

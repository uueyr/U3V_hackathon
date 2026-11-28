"""Step 8 · Explanations: BranchDecision → text + sources.

Job:     take the reviewed text for (rule, yellow reason) from data/explanations.json, fill in branch
         details from TreeParts (e.g. "4° from vertical, grows from ③") and the check → action texts
         from texts.py, attach sources via retrieve.by_topic().
Output:  list[Explanation], one per red / yellow branch (green: fixed "Keep" text)
"""
from __future__ import annotations

from .models import BranchDecision, Explanation, TreeParts


def explain_all(decisions: list[BranchDecision], parts: TreeParts) -> list[Explanation]:
    raise NotImplementedError("explain.explain_all: reviewed texts + details + sources")

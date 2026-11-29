"""Step 9 · Explanations: BranchDecision → text + sources.

Called once by main.py:   explanations = explain.explain_all(decisions, tree_parts)

Job:     take the reviewed text for (rule, yellow reason) from data/explanations.json, fill in branch
         details from TreeParts (e.g. "4° from vertical, grows from ③") and the check → action texts
         from texts.py, attach sources via passages_for().
Output:  list[Explanation], one per red / yellow branch (green: fixed "Keep" text)

Functions:
    explain_all(decisions, parts)   the step called by main.py
    passages_for(topic, k)          guide passages from data/knowledge.csv with that topic
                                    (also used by verify.py; never called by main.py)
"""
from __future__ import annotations

from .models import BranchDecision, Explanation, Source, TreeParts


def explain_all(decisions: list[BranchDecision], parts: TreeParts) -> list[Explanation]:
    raise NotImplementedError("explain.explain_all: reviewed texts + details + sources")


def passages_for(topic: str, k: int = 3) -> list[tuple[Source, str]]:
    """Guide passages for one topic.

    Input:   topic name as in the 'topic' column of data/knowledge.csv (e.g. "water_sprouts"), max count k
    Output:  up to k (Source, passage text) pairs; Source = passage id, guide name, url, page.
             Unknown topic → empty list.
    How:     plain lookup by topic, no AI and no vector search.
    """
    raise NotImplementedError("explain.passages_for: knowledge.csv rows for a topic")

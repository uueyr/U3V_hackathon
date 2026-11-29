"""Step 9 · Explanations: BranchDecision → text + sources. No AI.

Called once by main.py:   explanations = explain.explain_all(decisions, tree_parts)

Job:     pick the fixed texts (texts.py) for (rule, yellow reason), add branch facts from TreeParts
         and attach the guide passages chosen for that rule (texts.RULE_SOURCES).
Output:  list[Explanation], one per red / yellow branch. Every yellow one has a check and an
         action for both answers.

Functions:
    explain_all(decisions, parts)   the step called by main.py
    passages_for(topic, k)          guide passages from data/knowledge.csv with that topic
                                    (used when a rule has no passages of its own)
"""
from __future__ import annotations

import csv
from functools import lru_cache
from pathlib import Path

from . import texts
from .models import Branch, BranchDecision, Explanation, Source, TreeParts

KNOWLEDGE = Path(__file__).resolve().parent.parent / "data" / "knowledge.csv"


def explain_all(decisions: list[BranchDecision], parts: TreeParts) -> list[Explanation]:
    by_id = {b.id: b for b in parts.branches}
    return [_explain(d, by_id.get(d.branch_id)) for d in decisions if d.colour != "green"]


def passages_for(topic: str, k: int = 3) -> list[tuple[Source, str]]:
    """Guide passages for one topic.

    Input:   topic name as in the 'topic' column of data/knowledge.csv (e.g. "water_sprouts"), max count k
    Output:  up to k (Source, passage text) pairs; Source = passage id, guide name, page.
             Unknown topic → empty list.
    How:     plain lookup by topic, no AI and no vector search.
    """
    return [(_source(row), row["text"]) for row in _knowledge().values() if row["topic"] == topic][:k]


@lru_cache(maxsize=1)
def _knowledge() -> dict[str, dict]:
    with KNOWLEDGE.open(encoding="utf-8") as fh:
        return {row["id"]: row for row in csv.DictReader(fh)}


def _source(row: dict) -> Source:
    return Source(passage_id=row["id"], source=row["source"], page=int(row["page"]))


def _explain(d: BranchDecision, branch: Branch | None) -> Explanation:
    key = d.check_key or d.rule_id
    reason = d.yellow_reasons[0] if d.yellow_reasons else None      # None = red
    seen = texts.SEEN.get(key, "")
    why, how, action = seen, None, {}
    ids = list(texts.RULE_SOURCES.get(key, []))

    if reason is None:
        how, ids = texts.HOW_TO_CUT, ids + texts.CUT_SOURCES
    else:
        why = f"{seen} {texts.YELLOW[reason]['why']}".strip()
    if reason == "unclear_in_photo":                 # don't state what the check then asks
        why, action = texts.YELLOW[reason]["why"], texts.UNCLEAR_CHECKS[key]
    elif reason == "borderline":
        why = f"{why} Our suggestion: {d.proposed_action}"
        action = texts.BORDERLINE_CHECKS[key]
    elif reason == "depth_unknown":
        action = texts.DEPTH_CHECKS[{"R3_crossing": "crossing", "R4_inward": "inward"}.get(key, key)]
    elif reason == "narrow_fork":
        action, how = texts.YELLOW[reason], " ".join(texts.BIG_BRANCH_METHOD)
    elif reason == "big_cut":
        action, how = texts.BIG_CHECKS[key], " ".join(texts.BIG_BRANCH_METHOD)
        ids += texts.BIG_SOURCES[key] + texts.BIG_BRANCH_SOURCES
    elif reason == "too_tall":
        action, how = texts.YELLOW[reason], texts.YELLOW[reason]["how"]
    elif reason == "too_much_this_year":
        action, how = texts.NEXT_YEAR_CHECK, texts.YELLOW[reason]["action"]
        ids += texts.NEXT_YEAR_SOURCES

    if texts.WHY.get(key):
        why = f"{why} {texts.WHY[key]}"

    sources = [_source(_knowledge()[i]) for i in ids if i in _knowledge()]
    if not sources and d.topic:
        sources = [source for source, _ in passages_for(d.topic, 2)]

    detail = None
    if branch is not None and branch.role != "shoot_group":
        if branch.parent_id is not None:
            detail = f"Grows from branch {branch.parent_id}."
    return Explanation(branch_id=d.branch_id, why=why, how=how, check=action.get("check"),
                       if_yes=action.get("if_yes"), if_no=action.get("if_no"), detail=detail, sources=sources)

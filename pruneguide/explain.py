"""Step 9 · Explanations: BranchDecision → text + sources. No AI.

Called once by main.py:   explanations = explain.explain_all(decisions, tree_parts)

Job:     pick the fixed texts (texts.py) for (rule, yellow reason), add branch facts from TreeParts
         and attach the guide passages chosen for that rule (texts.RULE_SOURCES).
Output:  list[Explanation], one per red / yellow branch. Every yellow one has a check and an
         action for both answers.

Functions:
    explain_all(decisions, parts)   the step called by main.py
    passages_for(topic, k)          guide passages from data/knowledge.csv with that topic
                                    (fallback here; also meant for verify.py)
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
    why, how, action = d.reason_short + ".", None, {}
    ids = list(texts.RULE_SOURCES.get(key, []))

    if reason is None:
        how, ids = texts.HOW_TO_CUT, ids + texts.CUT_SOURCES
    elif reason == "unclear_in_photo":
        why = f"{d.reason_short}, but we can't see it clearly enough in the photo."
        action = texts.UNCLEAR_CHECKS.get(key, texts.YELLOW[reason])
    elif reason == "borderline":
        why = f"{d.reason_short}. Our suggestion: {d.proposed_action}"
        action = texts.BORDERLINE_CHECKS[key]
    elif reason == "depth_unknown":
        why = f"{d.reason_short}, but a photo can't show whether that is really so."
        action = texts.DEPTH_CHECKS[{"R3_crossing": "crossing", "R4_inward": "inward"}.get(key, key)]
    elif reason == "narrow_fork":
        why = f"{d.reason_short}. {texts.YELLOW[reason]['why']}"
        action, how = texts.YELLOW[reason], " ".join(texts.BIG_BRANCH_METHOD)
    elif reason == "big_cut":
        why = f"{d.reason_short}. {texts.YELLOW[reason]['why']}"
        action, how = texts.YELLOW[reason], " ".join(texts.BIG_BRANCH_METHOD)
        ids += texts.BIG_BRANCH_SOURCES
    elif reason == "too_much_this_year":
        why = f"{d.reason_short}. {texts.YELLOW[reason]['why']}"
        action, how = texts.NEXT_YEAR_CHECK, texts.YELLOW[reason]["action"]
        ids += texts.NEXT_YEAR_SOURCES

    sources = [_source(_knowledge()[i]) for i in ids if i in _knowledge()]
    if not sources and d.topic:
        sources = [source for source, _ in passages_for(d.topic, 2)]

    detail = None
    if branch is not None and branch.role != "shoot_group":
        detail = f"{branch.angle_from_vertical:.0f}° from straight up"
        if branch.parent_id is not None:
            detail += f", grows from branch {branch.parent_id}"
    return Explanation(branch_id=d.branch_id, why=why, how=how, check=action.get("check"),
                       if_yes=action.get("if_yes"), if_no=action.get("if_no"), detail=detail, sources=sources)

"""texts.py: every fixed text the user sees."""
from __future__ import annotations

import csv
import typing
from pathlib import Path

from pruneguide import texts
from pruneguide.models import YellowReason

KNOWLEDGE = Path(__file__).resolve().parent.parent / "data" / "knowledge.csv"


def all_texts() -> list[str]:
    out = []
    for value in vars(texts).values():
        if isinstance(value, str):
            out.append(value)
        elif isinstance(value, dict):
            out += [v for d in value.values() for v in (d.values() if isinstance(d, dict) else [d]) if isinstance(v, str)]
        elif isinstance(value, list):
            out += [v for v in value if isinstance(v, str)]
    return out


def test_every_yellow_reason_has_an_icon_label_and_why():
    for reason in typing.get_args(YellowReason):
        entry = texts.YELLOW[reason]
        assert entry["icon"] and entry["label"] and entry["why"], reason


def test_yellow_checks_always_say_what_to_do_for_both_answers():
    for reason, entry in texts.YELLOW.items():
        if entry.get("check"):
            assert entry["if_yes"] and entry["if_no"], reason


def test_never_tells_the_user_to_ask_an_expert():
    for text in all_texts():
        assert "expert" not in text.lower(), text


def test_cited_passages_exist_in_the_knowledge_base():
    ids = {row["id"] for row in csv.DictReader(KNOWLEDGE.open(encoding="utf-8"))}
    for pid in texts.DEAD_WOOD_SOURCES + texts.BIG_BRANCH_SOURCES + [texts.WRONG_SEASON_SOURCE]:
        assert pid in ids, pid

"""data/: knowledge.csv and fruit_trees_types.csv have the expected shape."""
from __future__ import annotations

import csv
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
TOPICS = {"water_sprouts", "suckers", "inward_growth", "crossing_branches", "narrow_crotch",
          "downward_branches", "competing_leaders", "dead_damaged_wood", "cut_technique",
          "removal_limit", "tree_shape", "general_principles"}
RULE_TOPICS = {"water_sprouts", "inward_growth", "crossing_branches", "narrow_crotch",
               "downward_branches", "removal_limit", "cut_technique"}


def rows(name):
    return list(csv.DictReader((DATA / name).open(encoding="utf-8")))


def test_knowledge_rows_are_complete_and_unique():
    knowledge = rows("knowledge.csv")
    assert len({r["id"] for r in knowledge}) == len(knowledge)
    for r in knowledge:
        assert all(r[c].strip() for c in ("id", "topic", "source", "url", "page", "text")), r["id"]
        assert r["topic"] in TOPICS, r["id"]
        assert r["page"].isdigit(), r["id"]


def test_every_rule_topic_has_at_least_two_passages():
    topics = [r["topic"] for r in rows("knowledge.csv")]
    for topic in RULE_TOPICS:
        assert topics.count(topic) >= 2, topic


def test_fruit_tree_types_use_valid_seasons_and_have_sources():
    for r in rows("fruit_trees_types.csv"):
        assert r["season"] in {"winter", "spring", "summer", "autumn"}, r
        assert r["fruit_group"] in {"pome", "stone"}, r
        assert r["source"] and r["url"] and r["page"].isdigit(), r

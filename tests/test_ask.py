"""ask.py: search the guides, answer, and always say which rule. Ollama is replaced by stand-ins."""
from __future__ import annotations

import urllib.error

import numpy as np
import pytest
from conftest import make_tree_parts

from backend import ask, explain, texts
from backend.models import BranchDecision

RED = BranchDecision(branch_id=5, colour="red", rule_id="R1_water_sprout", cut_certainty=0.9, reason_short="x")
KEPT = BranchDecision(branch_id=10, colour="green", rule_id="NONE", cut_certainty=0.05, reason_short="x")


def fake_embed(inputs):
    """Counts a few words: enough to rank passages about wound paint first for a question about paint."""
    words = ("sealant", "wound", "paint", "water sprout")
    v = np.array([[t.lower().count(w) for w in words] + [0.01] for t in inputs], np.float32)
    return v / np.linalg.norm(v, axis=1, keepdims=True)


@pytest.fixture(autouse=True)
def no_ollama(monkeypatch):
    ask._index.cache_clear()
    monkeypatch.setattr(ask, "_embed", fake_embed)
    monkeypatch.setattr(ask, "_generate", lambda prompt: "It shades the tree.")
    yield
    ask._index.cache_clear()


def explanation():
    return explain.explain_all([RED], make_tree_parts())[0]


def test_every_answer_names_its_rule_decision_and_passages():
    a = ask.ask("Why?", RED, explanation())
    assert a.rule == texts.RULE_NAMES["R1_water_sprout"] and a.decision == "Cut"
    assert a.ai_written and a.passages and a.label == texts.ASK_LABEL
    assert all(source.page > 0 for source, _ in a.passages)


def test_the_search_finds_passages_for_the_question_not_only_for_the_rule():
    a = ask.ask("Should I use wound paint or sealant?", RED, explanation())
    assert any("sealant" in text.lower() or "wound" in text.lower() for _, text in a.passages)


def test_the_model_is_told_the_decision_and_only_gets_those_passages(monkeypatch):
    seen = []
    monkeypatch.setattr(ask, "_generate", lambda prompt: seen.append(prompt) or "ok")
    ask.ask("Why?", RED, explanation())
    assert "Decision for this branch: CUT" in seen[0] and "Guide passages:" in seen[0]


def test_a_kept_branch_can_be_asked_about():
    a = ask.ask("Cut it too?", KEPT)
    assert a.decision == "Keep" and a.rule == texts.RULE_NAMES["NONE"]


def test_an_answer_sending_the_user_to_an_expert_is_replaced(monkeypatch):
    monkeypatch.setattr(ask, "_generate", lambda prompt: "Please ask an arborist.")
    a = ask.ask("Why?", RED, explanation())
    assert a.text == texts.ASK_NOT_COVERED and not a.ai_written


def test_without_ollama_the_passages_are_still_shown(monkeypatch):
    def down(*_):
        raise urllib.error.URLError("not running")
    monkeypatch.setattr(ask, "_embed", down)
    a = ask.ask("Why?", RED, explanation())
    assert a.text == texts.ASK_OFFLINE and a.passages and not a.ai_written


@pytest.mark.parametrize("question", ["Can I do this in summer?", "When should I cut it?", "Can I cut now?",
                                      "Is March too late?", "Which season is best?"])
def test_questions_about_when_never_reach_the_model(monkeypatch, question):
    monkeypatch.setattr(ask, "_generate", lambda prompt: pytest.fail("model was asked"))
    a = ask.ask(question, RED, explanation())
    assert a.text == texts.ASK_WHEN_ANY_TIME and not a.ai_written and a.label == texts.ASK_WHEN_LABEL


@pytest.mark.parametrize("question", ["What happens when I leave it?", "May I paint the cut?", "Will it fall off?"])
def test_other_questions_still_go_to_the_model(question):
    assert ask.ask(question, RED, explanation()).ai_written


def test_when_for_other_branches_gives_this_trees_months(apple_winter):
    hanging = BranchDecision(branch_id=5, colour="red", rule_id="R2_hanging", cut_certainty=0.9, reason_short="x")
    a = ask.ask("When can I cut it?", hanging, None, apple_winter)
    assert "January–March" in a.text and texts.ASK_WHEN_GOOD in a.text
    assert ask.ask("When?  Which month?", KEPT).text == texts.ASK_WHEN_KEEP


def test_when_without_a_tree_type_says_why_there_are_no_months():
    from datetime import date

    from backend import timing
    hanging = BranchDecision(branch_id=5, colour="red", rule_id="R2_hanging", cut_certainty=0.9, reason_short="x")
    a = ask.ask("When can I cut it?", hanging, None, timing.check("unspecified", date(2026, 2, 15)))
    assert a.text == texts.ASK_WHEN_NO_TREE

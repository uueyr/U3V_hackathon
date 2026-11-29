"""Step 8 · explain.py: decisions → explanations with sources.  (not built yet: spec tests)"""
from __future__ import annotations

from conftest import not_built

from pruneguide import explain
from pruneguide.models import BranchDecision


def sample_decisions():
    return [
        BranchDecision(branch_id=5, colour="red", rule_id="R02_water_sprout", topic="water_sprouts",
                       cut_certainty=0.95, reason_short="Water sprout, 3° from vertical", cut_point_px=(380, 520)),
        BranchDecision(branch_id=8, colour="yellow", rule_id="R04_crossing", topic="crossing_branches",
                       cut_certainty=0.58, reason_short="Seems to cross branch 7", yellow_reasons=["depth_unknown"]),
        BranchDecision(branch_id=10, colour="green", rule_id="NONE", cut_certainty=0.05, reason_short="No rule applies"),
    ]


@not_built
def test_red_and_yellow_get_an_explanation_with_sources(tree_parts):
    explanations = {e.branch_id: e for e in explain.explain_all(sample_decisions(), tree_parts)}
    for bid in (5, 8):
        assert explanations[bid].why and explanations[bid].sources


@not_built
def test_yellow_explanation_has_a_check_and_both_actions(tree_parts):
    e = next(e for e in explain.explain_all(sample_decisions(), tree_parts) if e.branch_id == 8)
    assert e.check and e.if_yes and e.if_no


@not_built
def test_red_explanation_says_how_to_cut(tree_parts):
    e = next(e for e in explain.explain_all(sample_decisions(), tree_parts) if e.branch_id == 5)
    assert e.how


@not_built
def test_no_explanation_tells_the_user_to_ask_an_expert(tree_parts):
    for e in explain.explain_all(sample_decisions(), tree_parts):
        text = " ".join(filter(None, [e.why, e.how, e.check, e.if_yes, e.if_no])).lower()
        assert "expert" not in text


# ── passages_for(): guide passages by topic ──────────────────────────────────
@not_built
def test_passages_for_a_topic_have_source_and_page():
    hits = explain.passages_for("water_sprouts", k=3)
    assert 1 <= len(hits) <= 3
    for source, text in hits:
        assert source.passage_id and source.source and source.page > 0 and text


@not_built
def test_passages_for_unknown_topic_is_empty():
    assert explain.passages_for("bananas") == []

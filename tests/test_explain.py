"""Step 9 · explain.py: decisions → explanations with sources."""
from __future__ import annotations

from conftest import make_tree_parts, sample_branches, sample_shoot_groups

from backend import explain, rules, texts
from backend.models import BranchDecision


def sample_decisions():
    return [
        BranchDecision(branch_id=5, colour="red", rule_id="R1_water_sprout", topic="water_sprouts",
                       cut_certainty=0.95, reason_short="Cut: grows 3° from straight up", cut_point_px=(380, 520)),
        BranchDecision(branch_id=8, colour="yellow", rule_id="R3_crossing", topic="crossing_branches",
                       cut_certainty=0.58, reason_short="Seems to cross branch 7", yellow_reasons=["depth_unknown"]),
        BranchDecision(branch_id=10, colour="green", rule_id="NONE", cut_certainty=0.05, reason_short="No rule applies"),
    ]


def test_red_and_yellow_get_an_explanation_with_sources(tree_parts):
    explanations = {e.branch_id: e for e in explain.explain_all(sample_decisions(), tree_parts)}
    assert set(explanations) == {5, 8}
    for bid in (5, 8):
        assert explanations[bid].why and explanations[bid].sources


def test_yellow_explanation_has_a_check_and_both_actions(tree_parts):
    e = next(e for e in explain.explain_all(sample_decisions(), tree_parts) if e.branch_id == 8)
    assert e.check and e.if_yes and e.if_no


def test_red_explanation_says_how_to_cut(tree_parts):
    e = next(e for e in explain.explain_all(sample_decisions(), tree_parts) if e.branch_id == 5)
    assert e.how


def test_every_kind_of_yellow_has_a_check_both_actions_and_sources():
    cases = [("R1_water_sprout", "unclear_in_photo", None), ("R2_hanging", "unclear_in_photo", None),
             ("R1_water_sprout", "borderline", None), ("R2_hanging", "borderline", None),
             ("R3_crossing", "depth_unknown", None), ("R4_inward", "depth_unknown", None),
             ("R5_narrow_fork", "narrow_fork", None), ("R1_water_sprout", "big_cut", None),
             ("R2_hanging", "too_much_this_year", None),
             ("SG_chunk", "unclear_in_photo", "group_up"), ("SG_chunk", "unclear_in_photo", "group_down"),
             ("SG_chunk", "depth_unknown", "inward_group"), ("R1_water_sprout", "unclear_in_photo", "forked_tip"),
             ("R8_too_tall", "too_tall", None)]
    for rule, reason, key in cases:
        d = BranchDecision(branch_id=5, colour="yellow", rule_id=rule, cut_certainty=0.5, reason_short="x",
                           yellow_reasons=[reason], check_key=key, proposed_action="Keep it.")
        e = explain.explain_all([d], make_tree_parts())[0]
        assert e.check and e.if_yes and e.if_no and e.sources, (rule, reason, key)
        assert "expert" not in " ".join(filter(None, [e.why, e.how, e.check, e.if_yes, e.if_no])).lower()


def test_a_hanging_branch_is_not_asked_whether_it_grows_up():
    d = BranchDecision(branch_id=6, colour="yellow", rule_id="R2_hanging", cut_certainty=0.5, reason_short="x",
                       yellow_reasons=["unclear_in_photo"])
    assert "straight up" not in explain.explain_all([d], make_tree_parts())[0].check


def test_the_rules_output_can_always_be_explained():
    parts = make_tree_parts(sample_branches() + sample_shoot_groups())
    decisions = rules.colour_branches(parts)
    explanations = explain.explain_all(decisions, parts)
    assert len(explanations) == sum(d.colour != "green" for d in decisions)
    assert all(e.sources for e in explanations)


def test_chosen_sources_exist():
    ids = [i for group in texts.RULE_SOURCES.values() for i in group] + texts.CUT_SOURCES + texts.NEXT_YEAR_SOURCES
    assert set(ids) <= set(explain._knowledge())


# ── passages_for(): guide passages by topic ──────────────────────────────────
def test_passages_for_a_topic_have_source_and_page():
    hits = explain.passages_for("water_sprouts", k=3)
    assert 1 <= len(hits) <= 3
    for source, text in hits:
        assert source.passage_id and source.source and source.page > 0 and text


def test_passages_for_unknown_topic_is_empty():
    assert explain.passages_for("bananas") == []

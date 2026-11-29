"""Step 7 · rules.py: TreeParts → one BranchDecision per branch.  (rules + the four safeguards)

Uses the hand-made sample tree from conftest.py:
  0 trunk · 1 leader · 2,3,4 main limbs · 9 main limb with a narrow fork
  5 water sprout · 6 hanging · 7/8 crossing (8 thinner) · 10 plain side branch · 11 borderline sprout (19°)
"""
from __future__ import annotations

from conftest import UP, make_branch, make_tree_parts, sample_branches

from backend import parameters as P
from backend import rules


def decide(parts, factor=1.0):
    return {d.branch_id: d for d in rules.colour_branches(parts, factor)}


def test_one_decision_per_branch(tree_parts):
    assert len(decide(tree_parts)) == len(tree_parts.branches)


def test_water_sprout_is_red_with_a_cut_mark(tree_parts):
    d = decide(tree_parts)[5]
    assert d.colour == "red" and d.cut_certainty >= P.RED_FROM
    assert d.cut_point_px is not None


def test_hanging_branch_is_red(tree_parts):
    assert decide(tree_parts)[6].colour == "red"


def test_thinner_of_two_crossing_branches_is_yellow_depth_unknown(tree_parts):
    d = decide(tree_parts)[8]
    assert d.colour == "yellow" and "depth_unknown" in d.yellow_reasons


def test_narrow_fork_is_yellow(tree_parts):
    d = decide(tree_parts)[9]
    assert d.colour == "yellow" and "narrow_fork" in d.yellow_reasons


def test_borderline_angle_is_yellow_with_a_proposed_action(tree_parts):
    d = decide(tree_parts)[11]
    assert d.colour == "yellow" and "borderline" in d.yellow_reasons
    assert d.proposed_action


def test_plain_side_branch_is_green(tree_parts):
    assert decide(tree_parts)[10].colour == "green"


def test_trunk_leader_and_main_limbs_are_never_red(tree_parts):
    decisions = decide(tree_parts)
    for b in tree_parts.branches:
        if b.role in ("trunk", "leader", "scaffold"):
            assert decisions[b.id].colour != "red", b.id


def test_every_branch_has_a_certainty_between_0_and_1(tree_parts):
    for d in decide(tree_parts).values():
        assert 0 <= d.cut_certainty <= 1


def test_yellow_branches_always_have_a_reason_and_others_none(tree_parts):
    for d in decide(tree_parts).values():
        assert bool(d.yellow_reasons) == (d.colour == "yellow"), d.branch_id


def test_lower_photo_confidence_lowers_certainty(tree_parts):
    full, partly = decide(tree_parts, 1.0)[5], decide(tree_parts, 0.5)[5]
    assert partly.cut_certainty < full.cut_certainty


def test_never_more_than_one_third_cut_in_one_year():
    # add many water sprouts so that cutting all of them would exceed one third
    branches = sample_branches()
    for i in range(20):
        x = 300 + i * 20
        branches.append(make_branch(100 + i, "side", 2, (x, 500), (x + 3, 320), 8, (-250, -230)))   # short: may be red
    decisions = decide(make_tree_parts(branches))
    later = [d for d in decisions.values() if "too_much_this_year" in d.yellow_reasons]
    assert later and all(d.cut_next_year for d in later)
    by_id = {b.id: b for b in branches}
    wood = lambda ids: sum(by_id[i].length * by_id[i].thickness for i in ids)
    reds = [i for i, d in decisions.items() if d.colour == "red"]
    canopy = [i for i, b in by_id.items() if b.role not in ("trunk", "leader")]
    assert wood(reds) <= P.MAX_REMOVAL_SHARE * wood(canopy) + 1e-9


# ── Shoot groups: chunks of thin growth, kept or cut as a whole at their base ─
def group_parts():
    from conftest import sample_shoot_groups
    return make_tree_parts(branches=sample_branches() + sample_shoot_groups())


def test_upright_shoot_group_is_only_yellow_cut_at_its_base():
    d = decide(group_parts())[20]
    assert d.colour == "yellow" and d.cut_point_px == (300, 480)


def test_hanging_shoot_group_is_only_yellow():
    assert decide(group_parts())[21].colour == "yellow"


def test_inward_shoot_group_is_yellow_depth_unknown():
    d = decide(group_parts())[22]
    assert d.colour == "yellow" and "depth_unknown" in d.yellow_reasons


def test_a_shoot_group_is_not_marked_just_for_sitting_in_the_middle():
    assert decide(group_parts())[23].colour == "green"       # crowding is not measured, so no guess


def test_a_group_counts_as_upright_only_if_most_of_its_shoots_are():
    parts = group_parts()
    group = next(b for b in parts.branches if b.id == 24)    # outward, outer crown
    group.points = [(760, 440), (762, 380)]                  # the bunch's own arrow points up …
    group.shoots = [[(760, 440), (800, 440)], [(760, 430), (800, 425)], [(760, 420), (761, 390)]]   # … most shoots don't
    group.angle_from_vertical = 2.0
    assert decide(parts)[24].colour == "green"


def test_outward_shoot_group_on_the_outer_crown_is_kept():
    assert decide(group_parts())[24].colour == "green"


# ── Safeguards ───────────────────────────────────────────────────────────────
def test_a_branch_traced_with_doubt_is_never_red():
    branches = sample_branches()
    next(b for b in branches if b.id == 5).confidence = 0.6
    d = decide(make_tree_parts(branches))[5]
    assert d.colour == "yellow" and "unclear_in_photo" in d.yellow_reasons


def test_upright_end_of_a_limb_is_not_a_water_sprout():
    branches = sample_branches() + [make_branch(40, "side", 2, (252, 422), (255, 300), 5, (-250, -230))]
    assert decide(make_tree_parts(branches))[40].colour != "red"


def test_at_most_a_few_red_cuts_per_tree():
    branches = sample_branches()
    for i in range(12):
        x = 300 + i * 15
        branches.append(make_branch(100 + i, "side", 2, (x, 520), (x + 2, 470), 3, (-250, -230)))
    assert sum(d.colour == "red" for d in decide(make_tree_parts(branches)).values()) <= P.MAX_RED_PER_TREE


def test_a_long_branch_is_never_red_even_if_it_looks_like_a_water_sprout():
    branches = sample_branches() + [make_branch(41, "side", 2, (330, 500), (340, 180), 6, (-250, -230))]
    d = decide(make_tree_parts(branches))[41]
    assert d.colour == "yellow" and "big_cut" in d.yellow_reasons


def test_a_hanging_main_limb_is_not_marked_for_its_direction():
    branches = sample_branches() + [make_branch(50, "scaffold", 0, (500, 650), (700, 800), 17, (0, -1))]
    assert decide(make_tree_parts(branches))[50].colour == "green"


def test_close_to_the_limit_with_room_around_it_is_kept():
    branches = sample_branches()
    next(b for b in branches if b.id == 8).points = [(600, 560), (420, 380)]     # 11 no longer crowded
    assert decide(make_tree_parts(branches))[11].colour == "green"


def test_a_few_upright_shoots_do_not_mark_a_whole_bunch():
    parts = group_parts()
    group = next(b for b in parts.branches if b.id == 20)
    group.shoots = group.shoots[:2] + [[(300, 480), (220, 478)]] * 4        # sideways, away from the trunk
    assert decide(parts)[20].colour == "green"


def test_an_upright_branch_beside_the_leader_is_cut_on_apple_but_not_on_peach():
    parts = make_tree_parts(sample_branches() + [make_branch(60, "side", 1, (502, 500), (550, 400), 5, UP)])
    apple = {d.branch_id: d for d in rules.colour_branches(parts, 1.0, "apple")}[60]
    assert apple.colour == "red" and apple.rule_id == "R6_competitor"
    for tree in ("peach", None):
        assert {d.branch_id: d for d in rules.colour_branches(parts, 1.0, tree)}[60].colour != "red"


def test_one_arm_of_a_forked_tip_is_not_cut_as_a_water_sprout():
    parts = make_tree_parts(sample_branches() + [make_branch(61, "side", 2, (380, 540), (385, 360), 5, (-250, -230))])
    d = decide(parts)[61]
    assert d.colour == "yellow" and d.check_key == "forked_tip"


def test_a_branch_reaching_higher_than_the_leader_is_never_cut_as_a_competitor():
    parts = make_tree_parts(sample_branches() + [make_branch(62, "side", 0, (500, 650), (540, 150), 5, UP)])
    d = {d.branch_id: d for d in rules.colour_branches(parts, 1.0, "apple")}[62]
    assert d.rule_id != "R6_competitor"


def test_a_side_branch_carrying_its_limb_on_is_kept():
    # limb 2 runs from (500, 650) to (250, 420): this one starts near its end and keeps its direction
    parts = make_tree_parts(sample_branches() + [make_branch(70, "side", 2, (300, 466), (170, 350), 5, (-250, -230))])
    d = decide(parts)[70]
    assert d.colour == "green" and d.reason_short == "A thick branch carrying on"


def test_a_height_limit_marks_only_what_reaches_above_it_and_never_the_trunk(tree_parts):
    decisions = rules.colour_branches(tree_parts)
    before = {d.branch_id: d.colour for d in decisions}
    rules.limit_height(decisions, tree_parts, 300)                # leader reaches y = 200
    after = {d.branch_id: d for d in decisions}
    assert after[1].rule_id == "R8_too_tall" and after[1].colour == "yellow" and after[1].cut_point_px[1] == 300
    assert after[0].colour == "green" and after[10].colour == before[10]      # trunk and a low branch unchanged
    rules.limit_height(decisions, tree_parts, 1100)               # a line inside the trunk is lifted above it
    assert {d.branch_id: d for d in decisions}[0].colour == "green"

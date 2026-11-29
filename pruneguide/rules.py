"""Step 8 · Colour branches (rules): TreeParts → one BranchDecision per branch. No AI.

Called once by main.py:   decisions = rules.colour_branches(tree_parts, confidence_factor)

Cut certainty = the LOWEST of: how sure detection is (branch confidence × photo confidence),
how clearly the rule is met, and how far a flat photo can show it.
≥ RED_FROM 🔴 cut · ≥ YELLOW_FROM 🟡 be careful (check at the tree) · otherwise 🟢 keep.

Branch rules, in this order (the first that matches decides):
  R1 water sprout   side branch within WATER_SPROUT_MAX_DEG of straight up, growing from a main
                    limb or the leader, NOT at that limb's end                          → 🔴
  R2 hanging        side branch pointing HANGING_MIN_DEG or more from up                → 🔴
  R3 crossing       the thinner of two side branches that cross in the photo            → 🟡 ?
  R4 inward         tip closer to the trunk axis than the base                          → 🟡 ?
  R5 narrow fork    main limb, or branch from trunk / leader, leaving at < NARROW_FORK_DEG → 🟡 ⑂
  Near a limit (borderline band) → 🟡 ≈ with a proposed action from the surroundings.

SAFEGUARDS (the tracing from one photo is not perfect, so the advice is cautious):
  0. A long or thick branch (MAIN_LIMB_MIN_LENGTH / MAIN_LIMB_MIN_THICKNESS) is never 🔴, only 🟡 ⚠:
     it may be a main limb or the leader that was not recognised.
  1. "Water sprout" only on a main limb or leader and away from its end: an upturned branch
     tip is not a water sprout.
  2. A branch traced with doubt (confidence < 1) is never 🔴.
  3. Chunks (clusters of short shoots) are at most 🟡.
  4. At most MAX_RED_PER_TREE 🔴 (the most certain), and never more than one-third of the wood
     (without trunk and leader) or MAX_LARGE_CUTS large cuts; the rest → 🟡 ⏳ "cut next year".
  Trunk and leader are always 🟢; a main limb that matches a rule is only 🟡 ⚠ big cut.

All numbers: parameters.py. Fixed texts for each yellow reason: texts.py.
"""
from __future__ import annotations

import math

from . import parameters as P
from .models import Branch, BranchDecision, TreeParts

PROTECTED = ("trunk", "leader", "scaffold")
TOPIC = {"R1_water_sprout": "water_sprouts", "R2_hanging": "downward_branches",
         "R3_crossing": "crossing_branches", "R4_inward": "inward_growth",
         "R5_narrow_fork": "narrow_crotch", "SG_chunk": "general_principles"}


# ── The step called by main.py ───────────────────────────────────────────────
def colour_branches(parts: TreeParts, confidence_factor: float = 1.0) -> list[BranchDecision]:
    """One decision per branch, in the order of parts.branches.

    Input:   TreeParts from measure.py, confidence factor of the photo (leaf and quality check)
    Output:  list[BranchDecision]
    """
    by_id = {b.id: b for b in parts.branches}
    axis = parts.crown.centre_axis_x * parts.image_size[0]
    crossing = _crossing_pairs(parts.branches)
    decisions = []
    for b in parts.branches:
        sure = b.confidence * confidence_factor
        if b.role == "shoot_group":
            decisions.append(_chunk(b, sure, parts, axis))
        elif b.role in ("trunk", "leader", "twig"):
            decisions.append(_keep(b, "Trunk or leader: always keep" if b.role != "twig" else "Small twig"))
        else:
            decisions.append(_branch(b, by_id, sure, parts, axis, crossing.get(b.id)))
    _limit_cuts(decisions, by_id)
    return decisions


# ── Branch rules ─────────────────────────────────────────────────────────────
def _branch(b: Branch, by_id: dict, sure: float, parts: TreeParts, axis: float, crosses: int | None) -> BranchDecision:
    """Apply R1–R5 to one side branch or main limb."""
    parent = by_id.get(b.parent_id)
    angle = b.angle_from_vertical
    rule = margin = detail = None

    if parent and parent.role in ("scaffold", "leader") and b.role == "side" and not _at_end(b, parent) \
            and angle <= P.WATER_SPROUT_MAX_DEG + P.WATER_SPROUT_BAND_DEG:
        rule, detail = "R1_water_sprout", f"grows {angle:.0f}° from straight up out of a limb"
        margin = 1.0 if angle <= P.WATER_SPROUT_MAX_DEG - P.WATER_SPROUT_BAND_DEG else None
    elif angle >= P.HANGING_MIN_DEG - P.HANGING_BAND_DEG:
        rule, detail = "R2_hanging", f"hangs down, {angle:.0f}° from straight up"
        margin = 1.0 if angle >= P.HANGING_MIN_DEG + P.HANGING_BAND_DEG else None

    if rule:
        large = b.thickness >= P.MAIN_LIMB_MIN_THICKNESS or b.length >= P.MAIN_LIMB_MIN_LENGTH
        if b.role == "scaffold" or large:                         # safeguard 0: never cut a big branch automatically
            return _yellow(b, rule, "big_cut", sure, f"Large branch that {detail}", parts)
        if margin is None:                                        # inside the borderline band
            action = ("Cut it: it is crowding its neighbours." if _crowded(b, parts)
                      else "Keep it: it has room and can fill the gap.")
            return _yellow(b, rule, "borderline", sure, f"Almost: {detail}", parts, action)
        certainty = min(sure, margin, P.VIEW_RELIABILITY_CLEAR)
        if b.confidence < 1 or certainty < P.RED_FROM:            # safeguard 2
            return _yellow(b, rule, "unclear_in_photo", certainty, f"Seems it {detail}", parts)
        return BranchDecision(branch_id=b.id, colour="red", rule_id=rule, topic=TOPIC[rule],
                              cut_certainty=round(certainty, 2), reason_short=f"Cut: {detail}",
                              cut_point_px=_cut_point(b, parts))

    if crosses is not None and b.role == "side":
        return _yellow(b, "R3_crossing", "depth_unknown", sure, f"Seems to cross branch {crosses}", parts)
    if b.role == "side" and abs(b.points[0][0] - axis) - abs(b.points[-1][0] - axis) \
            >= P.INWARD_MIN_SHARE * parts.tree_height_px:
        return _yellow(b, "R4_inward", "depth_unknown", sure, "Seems to grow into the centre", parts)
    forms_the_frame = parent and (b.role == "scaffold" or parent.role in ("trunk", "leader"))
    if forms_the_frame and b.fork_angle is not None and b.fork_angle < P.NARROW_FORK_DEG:
        return _yellow(b, "R5_narrow_fork", "narrow_fork", sure, f"Narrow fork, {b.fork_angle:.0f}°", parts)
    return _keep(b, "No rule applies")


def _chunk(b: Branch, sure: float, parts: TreeParts, axis: float) -> BranchDecision:
    """A cluster of short shoots: at most 🟡 (safeguard 3), else keep: it carries fruit buds."""
    base, centre = b.points[0], b.points[-1]
    if b.angle_from_vertical <= P.SHOOT_GROUP_UP_DEG:
        why, reason, key = "Shoots growing straight up", "unclear_in_photo", "group_up"
    elif b.angle_from_vertical >= P.SHOOT_GROUP_DOWN_DEG:
        why, reason, key = "Shoots hanging down", "unclear_in_photo", "group_down"
    elif abs(base[0] - axis) - abs(centre[0] - axis) >= P.INWARD_BAND * parts.tree_height_px:
        why, reason, key = "Shoots growing into the centre", "depth_unknown", "inward_group"
    elif abs(base[0] - axis) <= P.CENTRE_ZONE_SHARE * parts.crown.width * parts.tree_height_px:
        why, reason, key = "Cluster in the crown centre", "depth_unknown", "crowded_group"
    else:
        return _keep(b, "Cluster of short shoots with room: fruiting wood")
    decision = _yellow(b, "SG_chunk", reason, sure, why, parts)
    decision.check_key = key
    return decision


# ── Safeguard 4 · not too much in one year ───────────────────────────────────
def _limit_cuts(decisions: list[BranchDecision], by_id: dict) -> None:
    """Keep the most certain 🔴 within MAX_RED_PER_TREE, MAX_LARGE_CUTS and MAX_REMOVAL_SHARE of
    the canopy's wood (length × thickness, trunk and leader not counted); the others become
    🟡 ⏳ cut next year."""
    wood = lambda i: by_id[i].length * by_id[i].thickness
    budget = P.MAX_REMOVAL_SHARE * sum(wood(i) for i in by_id if by_id[i].role not in ("trunk", "leader"))
    used = count = large = 0
    for d in sorted((d for d in decisions if d.colour == "red"), key=lambda d: -d.cut_certainty):
        is_large = by_id[d.branch_id].thickness >= P.MAIN_LIMB_MIN_THICKNESS
        if count < P.MAX_RED_PER_TREE and used + wood(d.branch_id) <= budget \
                and not (is_large and large >= P.MAX_LARGE_CUTS):
            used += wood(d.branch_id)
            count += 1
            large += is_large
            continue
        d.colour, d.yellow_reasons, d.cut_next_year = "yellow", ["too_much_this_year"], True
        d.reason_short = "Cut next year: " + d.reason_short.removeprefix("Cut: ")


# ── Helpers ──────────────────────────────────────────────────────────────────
def _keep(b: Branch, why: str) -> BranchDecision:
    return BranchDecision(branch_id=b.id, colour="green", rule_id="NONE", cut_certainty=0.05, reason_short=why)


def _yellow(b: Branch, rule: str, reason: str, sure: float, why: str, parts: TreeParts,
            action: str | None = None) -> BranchDecision:
    certainty = min(max(min(sure, P.VIEW_RELIABILITY_AMBIGUOUS), P.YELLOW_FROM), P.RED_FROM - 0.01)
    return BranchDecision(branch_id=b.id, colour="yellow", rule_id=rule, topic=TOPIC[rule],
                          cut_certainty=round(certainty, 2), reason_short=why, yellow_reasons=[reason],
                          proposed_action=action, cut_point_px=_cut_point(b, parts))


def _cut_point(b: Branch, parts: TreeParts) -> tuple[int, int]:
    """A little way out from where the branch starts (outside the collar): CUT_OFFSET_SHARE."""
    if b.role == "shoot_group":
        return b.points[0]
    left = P.CUT_OFFSET_SHARE * parts.tree_height_px
    for p, q in zip(b.points, b.points[1:]):
        step = math.dist(p, q)
        if step >= left and step:
            return (int(p[0] + (q[0] - p[0]) * left / step), int(p[1] + (q[1] - p[1]) * left / step))
        left -= step
    return b.points[0]


def _at_end(b: Branch, parent: Branch) -> bool:
    """Does the branch start at the end of its parent (then it is the parent's tip, not a sprout)?"""
    length = sum(math.dist(p, q) for p, q in zip(parent.points, parent.points[1:]))
    return math.dist(b.points[0], parent.points[-1]) < P.SPROUT_NOT_AT_END_SHARE * length


def _crowded(b: Branch, parts: TreeParts) -> bool:
    near = P.CROWDED_DISTANCE * parts.tree_height_px
    return any(o.id != b.id and o.role == "side" and math.dist(o.points[0], b.points[0]) < near for o in parts.branches)


def _crossing_pairs(branches: list[Branch]) -> dict[int, int]:
    """{id of the thinner side branch: id of the branch it crosses in the photo}."""
    def side_of(p, q, r) -> float:
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    def cross(a: Branch, b: Branch) -> bool:
        return any(side_of(p, q, r) * side_of(p, q, s) < 0 and side_of(r, s, p) * side_of(r, s, q) < 0
                   for p, q in zip(a.points, a.points[1:]) for r, s in zip(b.points, b.points[1:]))

    result: dict[int, int] = {}
    sides = [b for b in branches if b.role in ("side", "scaffold")]
    for i, a in enumerate(sides):
        for b in sides[i + 1:]:
            if a.parent_id == b.id or b.parent_id == a.id or math.dist(a.points[0], b.points[0]) < 5:
                continue
            if cross(a, b):
                thin, other = (a, b) if a.thickness <= b.thickness else (b, a)
                result.setdefault(thin.id, other.id)
    return result

"""Step 8 · Colour branches (rules): TreeParts → one BranchDecision per branch. No AI.

Called once by main.py:   decisions = rules.colour_branches(tree_parts, confidence_factor)

Cut certainty = the LOWEST of: how sure detection is (branch confidence × photo confidence),
how clearly the rule is met, and how far a flat photo can show it.
≥ RED_FROM 🔴 cut · ≥ YELLOW_FROM 🟡 be careful (check at the tree) · otherwise 🟢 keep.

Branch rules, in this order (the first that matches decides):
  R6 competitor     apple / pear / quince with a leader: thin, clearly traced branch off the trunk or
                    leader within COMPETITOR_MAX_DEG of straight up, ending below the leader's tip
                    (checked before R1)                                                    → 🔴
  R1 water sprout   side branch within WATER_SPROUT_MAX_DEG of straight up, growing from a main
                    limb or the leader, NOT at that limb's end                          → 🔴
  R2 hanging        side branch pointing HANGING_MIN_DEG or more from up                → 🔴
  R3 crossing       the thinner of two side branches that cross in the photo            → 🟡 ?
  R4 inward         tip closer to the trunk axis than the base                          → 🟡 ?
  R5 narrow fork    main limb, or branch from trunk / leader, leaving at < NARROW_FORK_DEG → 🟡 ⑂
  Near a limit (borderline band) → 🟡 ≈ only if it is also crowded, else 🟢.

GREEN unless there is a solid reason: a main limb is never marked for its direction; a big branch only just
past a limit is kept; a narrow fork must stay narrow measured away from the joint (FORK_CHECKS); a bunch of
shoots needs most of its straight shoots to agree (BUNCH_SHARE).

A side branch that carries a thick branch (leader, main limb) on at its end, in the same direction,
is always 🟢 (CONTINUE_END_SHARE, CONTINUE_MAX_DEG): the tree keeps growing there.

SAFEGUARDS (the tracing from one photo is not perfect, so the advice is cautious):
  0. A long or thick branch (MAIN_LIMB_MIN_LENGTH / MAIN_LIMB_MIN_THICKNESS) is never 🔴, only 🟡 ⚠:
     it may be a main limb or the leader that was not recognised.
  1. "Water sprout" only on a main limb or leader and away from its end: an upturned branch
     tip is not a water sprout.
  2. A branch traced with doubt (confidence < 1) is never 🔴.
  3. Chunks (clusters of short shoots) are at most 🟡.
     A "water sprout" as long as the rest of its limb is a forked tip: only 🟡 (FORKED_TIP_RATIO).
  4. At most MAX_RED_PER_TREE 🔴 (the most certain), and never more than one-third of the wood
     (without trunk and leader) or MAX_LARGE_CUTS large cuts; the rest → 🟡 ⏳ "cut next year".
  Trunk and leader are always 🟢; a main limb can only be 🟡 for a narrow fork.

All numbers: parameters.py. Fixed texts for each yellow reason: texts.py.
"""
from __future__ import annotations

import math

from . import parameters as P
from .models import Branch, BranchDecision, TreeParts

PROTECTED = ("trunk", "leader", "scaffold")
TOPIC = {"R1_water_sprout": "water_sprouts", "R2_hanging": "downward_branches",
         "R3_crossing": "crossing_branches", "R4_inward": "inward_growth",
         "R5_narrow_fork": "narrow_crotch", "R6_competitor": "competing_leaders", "R8_too_tall": "tree_shape", "SG_chunk": "general_principles"}


# ── The step called by main.py ───────────────────────────────────────────────
def colour_branches(parts: TreeParts, confidence_factor: float = 1.0,
                    tree_type: str | None = None) -> list[BranchDecision]:
    """One decision per branch, in the order of parts.branches.

    Input:   TreeParts from measure.py, confidence factor of the photo (leaf and quality check),
             tree type (R6 only applies to LEADER_TREES)
    Output:  list[BranchDecision]
    """
    by_id = {b.id: b for b in parts.branches}
    axis = parts.crown.centre_axis_x * parts.image_size[0]
    crossing = _crossing_pairs(parts.branches)
    leader_top = min((y for b in parts.branches if b.role == "leader" for _, y in b.points), default=None)
    leader_tree = tree_type in P.LEADER_TREES and leader_top is not None
    decisions = []
    for b in parts.branches:
        sure = b.confidence * confidence_factor
        if b.role == "shoot_group":
            decisions.append(_chunk(b, sure, parts, axis))
        elif b.role in ("trunk", "leader", "twig"):
            decisions.append(_keep(b, "Trunk or leader: always keep" if b.role != "twig" else "Small twig"))
        elif _continues(b, by_id.get(b.parent_id), parts):
            decisions.append(_keep(b, "A thick branch carrying on"))
        elif leader_tree and _competes(b, by_id.get(b.parent_id), leader_top) and min(sure, P.VIEW_RELIABILITY_CLEAR) >= P.RED_FROM:
            decisions.append(BranchDecision(
                branch_id=b.id, colour="red", rule_id="R6_competitor", topic=TOPIC["R6_competitor"],
                cut_certainty=round(min(sure, P.VIEW_RELIABILITY_CLEAR), 2),
                reason_short="Cut: upright branch competing with the leader", cut_point_px=_cut_point(b, parts)))
        else:
            decisions.append(_branch(b, by_id, sure, parts, axis, crossing.get(b.id)))
    _limit_cuts(decisions, by_id)
    return decisions


# ── The user's height limit (web app: the line dragged on the picture) ───────
def limit_height(decisions: list[BranchDecision], parts: TreeParts, limit_y: float) -> None:
    """Branches reaching above the line become 🟡 "cut back to a side branch below the line" (pnw_p4_tree_shape,
    ohio_p20_removal_limit). Changes `decisions` in place. Never 🔴 by itself: the user decides.

    Input:   one decision per branch, TreeParts, the line's y in pixels
    The line can't cut into the trunk: it is kept above the trunk's top. Red branches stay red.
    """
    by_id = {b.id: b for b in parts.branches}
    trunk_top = min((y for b in parts.branches if b.role == "trunk" for _, y in b.points), default=None)
    if trunk_top is not None:
        limit_y = min(limit_y, trunk_top - 1)
    for i, d in enumerate(decisions):
        b = by_id[d.branch_id]
        if d.colour == "red" or b.role in ("trunk", "twig", "shoot_group") or min(y for _, y in b.points) >= limit_y:
            continue
        cut = b.points[0]                               # where the branch crosses the line
        for p, q in zip(b.points, b.points[1:]):
            if p[1] >= limit_y > q[1]:
                t = (p[1] - limit_y) / (p[1] - q[1])
                cut = (int(p[0] + (q[0] - p[0]) * t), int(limit_y))
                break
        decisions[i] = BranchDecision(branch_id=b.id, colour="yellow", rule_id="R8_too_tall", topic=TOPIC["R8_too_tall"],
                                      cut_certainty=0.5, reason_short="Above your height limit",
                                      yellow_reasons=["too_tall"], cut_point_px=cut)


# ── Branch rules ─────────────────────────────────────────────────────────────
def _branch(b: Branch, by_id: dict, sure: float, parts: TreeParts, axis: float, crosses: int | None) -> BranchDecision:
    """Apply R1–R5 to one side branch or main limb."""
    parent = by_id.get(b.parent_id)
    angle = b.angle_from_vertical
    rule = margin = detail = None

    if parent and parent.role in ("scaffold", "leader") and b.role == "side" and not _at_end(b, parent) \
            and angle <= P.WATER_SPROUT_MAX_DEG + P.WATER_SPROUT_BAND_DEG:
        rule, detail = "R1_water_sprout", "grows straight up from a bigger branch"
        margin = 1.0 if angle <= P.WATER_SPROUT_MAX_DEG - P.WATER_SPROUT_BAND_DEG else None
    elif angle >= P.HANGING_MIN_DEG - P.HANGING_BAND_DEG:
        rule, detail = "R2_hanging", "hangs down"
        margin = 1.0 if angle >= P.HANGING_MIN_DEG + P.HANGING_BAND_DEG else None

    if rule and b.role == "scaffold":                             # a main limb is the tree's frame: not cut for
        rule = None                                               # its direction; its fork is still checked below
    if rule:
        large = b.thickness >= P.MAIN_LIMB_MIN_THICKNESS or b.length >= P.MAIN_LIMB_MIN_LENGTH
        if large:                                                 # safeguard 0: never cut a big branch automatically
            only_just = (angle > P.WATER_SPROUT_MAX_DEG if rule == "R1_water_sprout" else angle < P.HANGING_MIN_DEG)
            if only_just:
                return _keep(b, "Big branch, only just past the limit")
            return _yellow(b, rule, "big_cut", sure, f"Large branch that {detail}", parts)
        if margin is None:                                        # inside the borderline band
            if not _crowded(b, parts):
                return _keep(b, "Close to the limit, with room to grow")
            return _yellow(b, rule, "borderline", sure, f"Almost: {detail}", parts, "Cut it: it is crowding its neighbours.")
        certainty = min(sure, margin, P.VIEW_RELIABILITY_CLEAR)
        if b.confidence < 1 or certainty < P.RED_FROM:            # safeguard 2
            return _yellow(b, rule, "unclear_in_photo", certainty, f"Seems it {detail}", parts)
        if rule == "R1_water_sprout" and _forked_tip(b, parent):
            decision = _yellow(b, rule, "unclear_in_photo", certainty, "Looks like a forked tip", parts)
            decision.check_key = "forked_tip"
            return decision
        return BranchDecision(branch_id=b.id, colour="red", rule_id=rule, topic=TOPIC[rule],
                              cut_certainty=round(certainty, 2), reason_short=f"Cut: {detail}",
                              cut_point_px=_cut_point(b, parts))

    if crosses is not None and b.role == "side":
        return _yellow(b, "R3_crossing", "depth_unknown", sure, f"Seems to cross branch {crosses}", parts)
    if b.role == "side" and abs(b.points[0][0] - axis) - abs(b.points[-1][0] - axis) \
            >= P.INWARD_MIN_SHARE * parts.tree_height_px:
        return _yellow(b, "R4_inward", "depth_unknown", sure, "Seems to grow into the centre", parts)
    forms_the_frame = parent and (b.role == "scaffold" or parent.role in ("trunk", "leader"))
    if forms_the_frame and b.fork_angle is not None and b.fork_angle < P.NARROW_FORK_DEG \
            and _still_narrow(b, parent, parts):
        return _yellow(b, "R5_narrow_fork", "narrow_fork", sure, "Narrow fork", parts)
    return _keep(b, "No rule applies")


def _chunk(b: Branch, sure: float, parts: TreeParts, axis: float) -> BranchDecision:
    """A cluster of short shoots: at most 🟡 (safeguard 3), else keep: it carries fruit buds."""
    base, centre = b.points[0], b.points[-1]
    h = parts.tree_height_px
    shoots = b.shoots or [b.points]

    def straight(line) -> bool:
        walked = sum(math.dist(p, q) for p, q in zip(line, line[1:]))
        return walked > 0 and math.dist(line[0], line[-1]) / walked >= P.SHOOT_STRAIGHT

    def up_angle(line) -> float:
        return math.degrees(math.atan2(abs(line[-1][0] - line[0][0]), line[0][1] - line[-1][1]))

    def clearly(test) -> bool:                      # enough real shoots agree, not just the average
        agreeing = sum(straight(s) and test(s) for s in shoots)
        return agreeing >= P.CHUNK_MIN_SHOOTS and agreeing >= P.BUNCH_SHARE * len(shoots)

    if clearly(lambda s: up_angle(s) <= P.SHOOT_GROUP_UP_DEG):
        why, reason, key = "Shoots growing straight up", "unclear_in_photo", "group_up"
    elif clearly(lambda s: up_angle(s) >= P.SHOOT_GROUP_DOWN_DEG):
        why, reason, key = "Shoots hanging down", "unclear_in_photo", "group_down"
    elif clearly(lambda s: abs(s[0][0] - axis) - abs(s[-1][0] - axis) >= P.INWARD_BAND * h):
        why, reason, key = "Shoots growing into the centre", "depth_unknown", "inward_group"
    else:
        return _keep(b, "Cluster of short shoots: fruiting wood")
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


def _continues(b: Branch, parent: Branch | None, parts: TreeParts) -> bool:
    """Is b the thick parent still growing: it starts near the parent's end and keeps its direction?"""
    if b.role != "side" or parent is None or parent.role not in ("leader", "scaffold"):
        return False
    points = parent.points
    total = sum(math.dist(p, q) for p, q in zip(points, points[1:]))
    nearest, walked, before, heading = math.inf, 0.0, 0.0, None
    x, y = b.points[0]
    for p, q in zip(points, points[1:]):
        dx, dy, step = q[0] - p[0], q[1] - p[1], math.dist(p, q)
        t = max(0.0, min(1.0, ((x - p[0]) * dx + (y - p[1]) * dy) / (step * step))) if step else 0.0
        away = math.dist((x, y), (p[0] + t * dx, p[1] + t * dy))
        if away < nearest:
            nearest, before, heading = away, walked + t * step, math.atan2(dx, -dy)
        walked += step
    if heading is None or not total or before < (1 - P.CONTINUE_END_SHARE) * total:
        return False
    far = P.ANGLE_SAMPLE_SHARE * 2 * parts.tree_height_px
    end = next((q for q in b.points if math.dist(b.points[0], q) >= far), b.points[-1])
    own = math.atan2(end[0] - x, y - end[1])
    return abs(math.degrees(math.atan2(math.sin(own - heading), math.cos(own - heading)))) <= P.CONTINUE_MAX_DEG


def _competes(b: Branch, parent: Branch | None, leader_top: int) -> bool:
    """A thin, clearly traced branch off the trunk or leader that grows almost straight up (R6).
    It must end below the leader's tip: one reaching higher may well be the real leader."""
    return (min(y for _, y in b.points) > leader_top and b.role == "side" and parent is not None and parent.role in ("trunk", "leader") and b.confidence == 1
            and b.angle_from_vertical <= P.COMPETITOR_MAX_DEG and b.thickness < P.MAIN_LIMB_MIN_THICKNESS)


def _forked_tip(b: Branch, parent: Branch) -> bool:
    """Is the shoot about as long as what is left of its limb beyond the fork? Then the limb just forks."""
    best, walked, before = math.inf, 0.0, 0.0                    # how far along the limb the shoot starts
    x, y = b.points[0]
    for p, q in zip(parent.points, parent.points[1:]):
        dx, dy, step = q[0] - p[0], q[1] - p[1], math.dist(p, q)
        t = max(0.0, min(1.0, ((x - p[0]) * dx + (y - p[1]) * dy) / (step * step))) if step else 0.0
        away = math.dist((x, y), (p[0] + t * dx, p[1] + t * dy))
        if away < best:
            best, before = away, walked + t * step
        walked += step
    length = sum(math.dist(p, q) for p, q in zip(b.points, b.points[1:]))
    return length >= P.FORKED_TIP_RATIO * (walked - before)


def _still_narrow(b: Branch, parent: Branch, parts: TreeParts) -> bool:
    """Is the fork also narrow when measured a little away from the joint? (FORK_CHECKS)"""
    h = parts.tree_height_px
    dense: list = []                                              # the parent's line, a point every ~2 px
    for p, q in zip(parent.points, parent.points[1:]):
        n = max(1, int(math.dist(p, q) // 2))
        dense += [(p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n) for i in range(n)]
    dense.append(parent.points[-1])
    at = min(range(len(dense)), key=lambda k: math.dist(dense[k], b.points[0]))

    def along(distance: float):
        walked = 0.0
        for p, q in zip(b.points, b.points[1:]):
            walked += math.dist(p, q)
            if walked >= distance:
                return q
        return b.points[-1]

    def direction(p, q) -> float:
        return math.degrees(math.atan2(q[0] - p[0], p[1] - q[1]))

    for skip, reach, window in P.FORK_CHECKS:
        step = max(1, int(window * h / 2))
        stem = direction(dense[max(0, at - step)], dense[min(len(dense) - 1, at + step)])
        angle = abs((direction(along(skip * h), along((skip + reach) * h)) - stem + 180) % 360 - 180)
        if angle >= P.NARROW_FORK_DEG:
            return False
    return True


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

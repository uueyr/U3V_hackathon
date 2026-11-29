"""Step 8 · Colour branches (rules): TreeParts → one BranchDecision per branch.

Job:     structure (protect trunk, leader, main limbs) → branch rules (water sprout, inward, hanging,
         narrow fork) → pair rules (crossing) → shoot-group rules → borderline actions → cut certainty
         (lowest factor) → colour → one-third / 3-large-cuts limit → cut marks.

Shoot groups (role "shoot_group": a chunk of thin growth, kept or cut as a WHOLE at its base, the
thinning cut, nebraska_p5_cut_technique; twigs are never decided one by one, spurs bear the fruit,
pnw_p10_general_principles). Direction = base → centre, measured from straight up:
  SG1 upright thicket   direction ≤ SHOOT_GROUP_UP_DEG          → 🔴 cut at the base   (water_sprouts)
  SG2 hanging           direction ≥ SHOOT_GROUP_DOWN_DEG        → 🔴 cut at the base   (downward_branches)
  SG3 inward            centre closer to the trunk axis than its base
                                                                → 🟡 depth_unknown, check "inward_group"   (inward_growth)
  SG4 crowded           base in the crown centre (CENTRE_ZONE_SHARE of the crown width from the axis),
                        or another group right above / below within SHADE_DISTANCE
                                                                → 🟡 depth_unknown, check "crowded_group"  (general_principles)
  otherwise (outward or sideways, outer crown, free space)      → 🟢 keep: fruiting wood
  A group holding more than MAX_CHUNK_SHARE of the tree (tree_share) is never 🔴: only 🟡, because
  cutting it as a whole would remove too much.
  Cut point = the group's base, on the branch it grows from. Groups count toward the one-third
  limit by their area_share; over the limit, the most certain stay 🔴, the rest ⏳ next year.
Input:   confidence_factor from leaf_check.py × photo_check.py (partly leafy / some clutter)
Output:  list[BranchDecision]
Spec:    docs/rules.md (one card per rule) · all numbers in parameters.py
"""
from __future__ import annotations

from .models import BranchDecision, TreeParts


def colour_branches(parts: TreeParts, confidence_factor: float = 1.0) -> list[BranchDecision]:
    raise NotImplementedError("rules.colour_branches: rules → colour, certainty, reasons, cut marks")

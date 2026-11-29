"""parameters.py: every number in one place, relative values only."""
from __future__ import annotations

from pruneguide import parameters as P

SHARES = ["CLUTTER_CLEAN", "CLUTTER_MAX", "MIN_TREE_SHARE",
          "MAX_TREE_SHARE", "EDGE_MARGIN", "INWARD_MIN_SHARE", "MAIN_LIMB_MIN_THICKNESS", "TWIG_MAX_LENGTH",
          "MAX_REMOVAL_SHARE", "RED_FROM", "YELLOW_FROM", "INWARD_BAND", "CROWDED_DISTANCE",
          "FREE_SPACE_DISTANCE", "TOUCH_DISTANCE", "SHADE_DISTANCE", "THIN_RATIO", "CUT_OFFSET_SHARE",
          "MAX_DETACHED_SHARE", "PARTLY_LEAFY_CONFIDENCE", "CLUTTERED_CONFIDENCE", "UNCHECKED_CONFIDENCE",
          "TRUNK_POINTS_SPAN", "TRUNK_BASE_MIN_Y", "GAP_SKIP_BOTTOM", "GAP_RING_SHARE", "MIN_TREE_IN_AREA",
          "CLOSE_GAPS_SHARE", "MIN_TREE_PART_SHARE",
          "MAIN_LIMB_MIN_LENGTH"]


def test_shares_are_between_0_and_1():
    for name in SHARES:
        assert 0 < getattr(P, name) <= 1, name


def test_lower_limits_are_below_upper_limits():
    assert P.CLUTTER_CLEAN < P.CLUTTER_MAX
    assert P.YELLOW_FROM < P.RED_FROM
    assert P.MIN_TREE_SHARE < P.MAX_TREE_SHARE
    assert P.CROWDED_DISTANCE < P.FREE_SPACE_DISTANCE
    assert P.MIN_PHOTO_SIDE < P.MAX_PHOTO_SIDE


def test_angles_are_sensible():
    assert 0 < P.WATER_SPROUT_MAX_DEG < 45
    assert 90 < P.HANGING_MIN_DEG < 180
    assert 0 < P.NARROW_FORK_DEG < 90
    assert 0 < P.MAX_TILT_CORRECTION_DEG < 20


def test_guide_based_limits():
    assert abs(P.MAX_REMOVAL_SHARE - 1 / 3) < 1e-9      # nebraska_p8_removal_limit_2
    assert P.MAX_LARGE_CUTS == 3                         # nebraska_p8_narrow_crotch
    assert P.NARROW_FORK_DEG == 45                       # nebraska_p6, pnw_p2


def test_every_month_has_a_season():
    assert sorted(P.SEASON_BY_MONTH) == list(range(1, 13))

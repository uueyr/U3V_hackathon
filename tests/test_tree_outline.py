"""Step 5 · tree_outline.py: SAM 2 area → colour clean-up → trunk and branches only."""
from __future__ import annotations

import cv2
import numpy as np
from conftest import make_spot

from pruneguide import parameters as P
from pruneguide import tree_outline

SKY, BARK = (135, 180, 235), (80, 60, 45)


def drawn_tree():
    """Sky photo with a trunk and branches, and a filled-in 'SAM area' around the crown."""
    img = np.full((400, 300, 3), SKY, np.uint8)
    cv2.line(img, (150, 390), (150, 200), BARK, 16)                # trunk
    for end in [(60, 80), (240, 80), (150, 40), (90, 150)]:
        cv2.line(img, (150, 200), end, BARK, 5)                    # branches
    area = np.zeros((400, 300), bool)
    area[30:395, 40:260] = True                                    # crown + gaps, like SAM's blob
    lab = cv2.cvtColor(img, cv2.COLOR_RGB2LAB).astype(np.float32)
    return img, lab, area


def test_gaps_are_removed_and_branches_kept():
    img, lab, area = drawn_tree()
    points = [(150, 380), (150, 350), (150, 320)]
    tree = tree_outline._trunk_colours(lab, area, points)
    gap = tree_outline._gap_colours(lab, area)
    mask = tree_outline._keep_connected(tree_outline._remove_gaps(lab, area, tree, gap), points)
    assert mask[300, 150] and mask[120, 90]                        # trunk and a branch stay
    assert not mask[300, 80] and not mask[60, 150 + 40]            # sky between branches goes


def test_specks_not_connected_to_the_trunk_are_dropped():
    mask = np.zeros((100, 100), bool)
    mask[50:95, 48:52] = True                                      # trunk
    mask[10:13, 10:13] = True                                      # speck
    kept = tree_outline._keep_connected(mask, [(50, 90)])
    assert kept[70, 50] and not kept[11, 11]


def test_photo_issues():
    area = np.zeros((100, 100), bool)
    area[20:90, 40:60] = True
    assert tree_outline._photo_issues(area, (50, 88), cleaned=True) == []
    assert "no_trunk_base" in tree_outline._photo_issues(area, (50, 30), cleaned=True)
    assert "branches_like_background" in tree_outline._photo_issues(area, (50, 88), cleaned=False)
    area[0:5] = True
    assert "touches_edge" in tree_outline._photo_issues(area, (50, 88), cleaned=True)


def test_real_photo_gives_branches_inside_the_area(real_photo):
    result = tree_outline.outline(real_photo, make_spot())
    assert result.mask.shape == (real_photo.height, real_photo.width)
    assert result.cleaned and result.kept_share >= P.MIN_TREE_IN_AREA
    assert not (result.mask & ~result.area).any()                  # never outside SAM's area
    x, y = result.trunk_base
    assert result.mask[y, x]                                       # the trunk is in the mask
    assert 0 < result.tree_share < result.area.mean()              # gaps were removed


def test_thin_growth_becomes_shoot_groups_with_a_base_on_the_branch():
    mask = np.zeros((400, 300), np.uint8)
    cv2.line(mask, (150, 390), (150, 150), 1, 30)                  # trunk, 30 px thick
    cv2.line(mask, (150, 250), (60, 120), 1, 12)                   # side branch, 12 px: structure
    for x in range(200, 260, 6):                                   # twigs, 1 px: thin growth
        cv2.line(mask, (165, 230), (x, 120), 1, 1)
    mask = mask.astype(bool)
    structure, groups = tree_outline._split_structure(mask, mask, [(150, 380), (150, 350), (150, 320)])
    assert structure[300, 150] and structure[200, 115]             # trunk and side branch are structure
    assert not structure[130, 240]                                 # twigs are not
    assert groups and any(g.mask[130, 240] for g in groups)
    group = next(g for g in groups if g.mask[130, 240])
    assert structure[group.base[1], group.base[0]]                 # the cut point lies on the branch


def test_loose_structure_pieces_are_reconnected_along_the_mask():
    mask = np.zeros((300, 200), bool)
    mask[50:290, 96:104] = True                                    # one branch in the mask
    structure = mask.copy()
    structure[140:150] = False                                     # broken by the thickness split
    joined = tree_outline._reconnect(structure, mask, [(100, 280)], max_bridge=40)
    assert cv2.connectedComponents(joined.astype(np.uint8))[0] == 2          # background + one tree piece
    assert not (joined & ~cv2.dilate(mask.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)).any()
    far = tree_outline._reconnect(structure, mask, [(100, 280)], max_bridge=3)
    assert cv2.connectedComponents(far.astype(np.uint8))[0] == 3             # too long a gap stays loose


def test_flat_ground_beside_the_trunk_is_removed_but_limbs_stay():
    mask = np.zeros((400, 300), np.uint8)
    cv2.line(mask, (150, 390), (150, 60), 1, 20)                   # trunk
    cv2.line(mask, (150, 300), (60, 180), 1, 8)                    # a rising limb, low on the trunk
    mask[370:385, 60:240] = 1                                      # a flat patch of ground at the base
    cleaned = tree_outline._clean_beside_trunk(mask.astype(bool), [(150, 380), (150, 350), (150, 320)])
    assert cleaned[377, 150] and cleaned[200, 150]                 # trunk stays
    assert cleaned[220, 90]                                        # the limb stays
    assert not cleaned[377, 70] and not cleaned[377, 230]          # the ground goes


def test_reach_is_low_for_a_trunk_only_outline_and_fine_for_a_bigger_one():
    shape = np.zeros((400, 300), bool)
    shape[50:250, 60:240] = True
    shape[250:380, 140:160] = True
    trunk_only = np.zeros_like(shape)
    trunk_only[250:380, 140:160] = True
    assert tree_outline._reach(shape, shape) > 0.9
    assert tree_outline._reach(trunk_only, shape) < P.SAM_MIN_REACH
    bigger = np.ones_like(shape)
    assert tree_outline._reach(bigger, trunk_only) >= P.SAM_MIN_REACH      # a bigger outline is never "short"


def test_local_contrast_removes_hazy_gaps_but_not_against_a_dark_background():
    from PIL import Image
    gray = np.full((300, 300), 200, np.uint8)                      # sky
    gray[:, 148:153] = 40                                          # a branch (bark 40)
    gray[100:200, 156:166] = 170                                   # hazy blend between twigs
    img = Image.fromarray(np.dstack([gray] * 3))
    mask = np.ones(gray.shape, bool)
    out = tree_outline._local_contrast(img, mask, [(150, 280)])
    assert out[150, 150] and not out[150, 160] and not out[150, 60]
    dark = Image.fromarray(np.full((300, 300, 3), 50, np.uint8))   # background as dark as bark
    assert tree_outline._local_contrast(dark, mask, [(150, 280)]).all()


def test_an_oversized_chunk_is_split_by_where_it_joins_the_branches():
    structure = np.zeros((200, 300), bool)
    structure[100:110, 20:280] = True                              # one thick branch
    parts = np.zeros(structure.shape, np.int32)
    parts[60:62, 40:260] = 1                                       # one big thin chunk above it …
    parts[60:100, 60:62] = parts[60:100, 230:232] = 1              # … joined to the branch twice
    split, count = tree_outline._split_large(parts, 2, structure, limit=200, spacing=20)
    assert count == 3 and split[80, 61] != split[80, 231]
    assert ((split > 0) == (parts > 0)).all()                      # nothing lost

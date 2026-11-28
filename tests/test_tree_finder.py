"""Step 3 · tree_finder.py: photo → tree mask + leaf score.  (not built yet: spec tests)"""
from __future__ import annotations

from conftest import not_built

from pruneguide import parameters as P
from pruneguide import tree_finder


@not_built
def test_finds_the_trunk_and_not_the_sky(bare_tree_photo):
    result = tree_finder.find_tree(bare_tree_photo)
    w, h = bare_tree_photo.size
    assert result.mask[h - 100, w // 2]                  # trunk pixel is tree
    assert not result.mask[30, 30]                       # sky corner is not


@not_built
def test_mask_has_the_photo_size(bare_tree_photo):
    result = tree_finder.find_tree(bare_tree_photo)
    assert result.mask.shape == (bare_tree_photo.height, bare_tree_photo.width)


@not_built
def test_tree_share_is_a_fraction(bare_tree_photo):
    assert 0 < tree_finder.find_tree(bare_tree_photo).tree_share < 1


@not_built
def test_bare_tree_has_a_low_leaf_score(bare_tree_photo):
    assert tree_finder.find_tree(bare_tree_photo).leaf_score < P.LEAF_SHARE_BARE


@not_built
def test_leafy_tree_has_a_high_leaf_score(leafy_tree_photo):
    assert tree_finder.find_tree(leafy_tree_photo).leaf_score > P.LEAF_SHARE_MAX

"""Step 3 · Find tree (AI): photo → tree mask + leaf score.

Job:     SegFormer (parameters.SEGMENTATION_MODEL) or colour thresholding labels every pixel;
         keep "tree" (or "not sky", parameters.SEGMENTATION_MASK); keep only the shape connected
         to the trunk at the bottom; compute tree share of the photo and the leaf score.
Output:  TreeMask
"""
from __future__ import annotations

from PIL import Image

from .models import TreeMask


def find_tree(image: Image.Image) -> TreeMask:
    raise NotImplementedError("tree_finder.find_tree: segmentation → mask, tree_share, leaf_score")

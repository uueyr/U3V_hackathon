"""Step 5 · Detect branches: tree mask → TreeParts.

Job:     skeletonize the mask, split it at forks, measure every piece (relative length, thickness,
         angle, fork angle), assign roles (trunk, leader, scaffold, side, twig), build the crown,
         compute the clutter score and quality issues.
Tilt:    "up" = the photo's vertical edge. If the lower trunk leans by at most
         parameters.MAX_TILT_CORRECTION_DEG, treat it as phone tilt and subtract it from every
         branch angle; if it leans more, the tree itself leans: don't correct, lower the confidence
         of angle-based results. The photo is never rotated; only the angle numbers are corrected.
Output:  TreeParts
"""
from __future__ import annotations

from PIL import Image

from .models import TreeMask, TreeParts


def build_tree_parts(mask: TreeMask, image: Image.Image) -> TreeParts:
    raise NotImplementedError("measure.build_tree_parts: skeleton → branches, roles, crown, clutter")

"""Thick branches carry on; other wood without a branch of its own is painted red.

Called by render.plan_image() when it is given the mask. Plain geometry, no AI.

    1. extend()      from the tip of a thick branch (trunk, leader, main limb), follow the mask on in the
                     SAME direction, across small gaps: that is the branch still growing, so it is kept
    2. cut_area()    mask pixels in the crown that belong to no detected branch and to no such
                     continuation → painted red

TEAM DECISION, not a rule from the guides: the guides never cut thin growth wholesale (spurs carry
fruit, and at most one third may be removed per year), so texts.THIN_RED_NOTE is shown with it.
Switch it off with parameters.PAINT_UNMARKED_RED.
"""
from __future__ import annotations

import math

import cv2
import numpy as np

from . import parameters as P
from .models import TreeParts

THICK = ("trunk", "leader", "scaffold")


def extend(mask: np.ndarray, line: list, tree_height: float) -> list[tuple[int, int]]:
    """The points beyond the line's tip, following the mask in the tip's direction.

    Input:   bool mask, the branch's centre line (base → tip, pixels), tree height in pixels
    Output:  new points (empty if the mask doesn't carry on that way)
    """
    tip = np.array(line[-1], float)
    back, walked = np.array(line[0], float), 0.0
    for p, q in zip(line[::-1], line[::-1][1:]):                # the point EXTEND_LOOK_BACK before the tip
        walked += math.dist(p, q)
        if walked >= P.EXTEND_LOOK_BACK * tree_height:
            back = np.array(q, float)
            break
    heading = tip - back
    if not np.linalg.norm(heading):
        return []
    first = heading = heading / np.linalg.norm(heading)
    step = max(3.0, P.EXTEND_STEP * tree_height)
    reach = max(step, P.EXTEND_MAX_GAP * tree_height)
    narrow = math.cos(math.radians(P.EXTEND_CONE_DEG))
    found: list[tuple[int, int]] = []
    here = tip
    for _ in range(400):
        x0, y0 = (int(max(0, v - reach - 1)) for v in here)
        x1, y1 = int(here[0] + reach + 2), int(here[1] + reach + 2)
        ys, xs = np.nonzero(mask[y0:y1, x0:x1])
        if not xs.size:
            break
        offsets = np.stack([xs + x0, ys + y0], axis=1) - here
        distance = np.linalg.norm(offsets, axis=1)
        ahead = (distance >= step / 2) & (distance <= reach)
        ahead[ahead] = (offsets[ahead] @ heading) / distance[ahead] >= narrow
        if not ahead.any():
            break
        near = ahead & (distance <= distance[ahead].min() + step)
        move = offsets[near].mean(axis=0)
        move /= np.linalg.norm(move)
        if move @ first < narrow:                                # it bends away: no longer the same direction
            break
        here = here + move * float(np.mean(distance[near]))
        heading = 0.7 * heading + 0.3 * move
        heading /= np.linalg.norm(heading)
        found.append((int(round(here[0])), int(round(here[1]))))
    return found


def cut_area(mask: np.ndarray, parts: TreeParts) -> tuple[np.ndarray, list[list]]:
    """(pixels to paint red, continuation lines of the thick branches)."""
    mask = mask.astype(bool)
    height = parts.tree_height_px
    width = cv2.distanceTransform(mask.astype(np.uint8), cv2.DIST_L2, 5)
    covered = np.zeros(mask.shape, np.uint8)
    continuations = []

    def cover(line: list) -> None:                               # as wide as the wood is along the line
        for p, q in zip(line, line[1:]):
            n = max(1, int(math.dist(p, q) // 2))
            for i in range(n + 1):
                x = min(mask.shape[1] - 1, max(0, int(p[0] + (q[0] - p[0]) * i / n)))
                y = min(mask.shape[0] - 1, max(0, int(p[1] + (q[1] - p[1]) * i / n)))
                around = width[max(0, y - 3): y + 4, max(0, x - 3): x + 4]
                cv2.circle(covered, (x, y), int(P.COVER_WIDTH * around.max()) + 2, 1, -1)

    for b in parts.branches:
        for line in (b.shoots if b.role == "shoot_group" else [b.points]):
            if b.role != "twig":
                cover(line)
        if b.role in THICK:
            more = extend(mask, b.points, height)
            if more:
                continuations.append([b.points[-1], *more])
                cover(continuations[-1])

    red = mask & (covered == 0)
    trunk = next((b for b in parts.branches if b.role == "trunk"), None)
    if trunk is None:                                            # no trunk found: don't guess what is crown
        return np.zeros_like(mask), continuations
    red[min(y for _, y in trunk.points):] = False                # nothing below the crown
    count, pieces, stats, _ = cv2.connectedComponentsWithStats(red.astype(np.uint8), connectivity=8)
    big = [i for i in range(1, count) if stats[i, cv2.CC_STAT_AREA] >= P.MIN_RED_PIECE * mask.size]
    return np.isin(pieces, big), continuations

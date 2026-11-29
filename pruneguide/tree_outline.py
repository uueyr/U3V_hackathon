"""Step 5 · Outline tree: photo + trunk points → our tree, pixel by pixel (trunk and branches only).

Called once by main.py:   mask = tree_outline.outline(image, spot)

Two stages:
  A) SAM 2 draws the AREA of our tree: everything that belongs to it, including the sky gaps
     between dense branches (SAM works on a grid of ~4–6 px, so gaps between twigs are filled).
     No background trees, houses or ground: SAM outlines the one object the trunk points are on.
  B) The colour clean-up turns that area into TREE ONLY: inside the area, pixels with the
     tree's colour that are connected to the trunk stay; pixels with the gap (sky) colour go.

═══════════════════════════════════════════════════════════════════════════════════════
HOW SAM 2 WORKS
═══════════════════════════════════════════════════════════════════════════════════════
SAM 2 ("Segment Anything", Meta) is a pre-trained network that outlines ONE object you point at.
It first turns the whole photo into an internal description (~1 s), then a small decoder turns
the prompt (our trunk points) into up to 3 candidate outlines: a small part, a bigger part, the
whole object. We take the largest one that contains the lowest trunk point = the whole tree.
No text, no training on our side. Model: parameters.SAM_MODEL (downloaded once, then cached).

═══════════════════════════════════════════════════════════════════════════════════════
HOW THE COLOUR CLEAN-UP WORKS (idea: compare the inside of the area with the majority colour;
the tree's lines are connected)
═══════════════════════════════════════════════════════════════════════════════════════
Inside a filled-in crown the MAJORITY colour is the sky between the branches. Both colours are
learned from THIS photo and compared in Lab colour space (close to how people see colour):
1. Tree colour: from small discs (TRUNK_SAMPLE_SHARE of the photo) on the trunk points:
   the trunk is always solid bark.
2. Gap colour: from a thin ring just outside the area, above the lowest GAP_SKIP_BOTTOM of the
   tree (the ground next to the trunk is not a gap): the sky around the crown. 3 colour groups
   (e.g. blue sky, white clouds, and branches of a neighbouring tree the ring crosses).
3. A pixel inside the area is gap, and removed, if it is close to a gap colour (within
   GAP_MAX_DISTANCE spreads) AND clearly closer to it than to the tree colour (by COLOUR_MARGIN).
   The second condition protects our bark when the ring also crossed bark (a neighbour tree).
   Everything else stays, also colours that are neither (a wall behind the crown: the clutter
   check deals with it). Thin twigs, whose pixels are mixed with the sky, stay.
4. Connected: only pixels connected to the trunk points stay (isolated specks go).
If almost nothing is left (less than MIN_TREE_IN_AREA of the area, e.g. snow on the branches
against a white sky), the branches can't be told apart from the sky: the clean-up is skipped,
the mask is SAM's area, and the issue "branches_like_background" asks for another photo.

═══════════════════════════════════════════════════════════════════════════════════════
THIN GROWTH → SHOOT GROUPS ("chunks")
═══════════════════════════════════════════════════════════════════════════════════════
Dense twigs can't be told apart one by one in a phone photo, and the guides never cut them one
by one: a crowded group is removed as a whole where it grows from its branch (thinning cut,
nebraska_p5_cut_technique), and spurs that carry fruit stay (pnw_p10_general_principles). So:
  structure     = the parts at least MIN_BRANCH_THICKNESS as thick as the trunk (trunk, limbs,
                  side branches) → measure.py turns them into branches
  shoot groups  = the thin rest, split into connected chunks; each gets its base (where it
                  touches the structure = the cut point), its centre and its size
                  → measure.py adds them as parts with role "shoot_group"; rules.py keeps or cuts them

Tested alternatives: learning the tree colour from the "thick" parts of the area fails on a
filled-in crown (its inside is sky); learning only the gap colour fails when the ring crosses a
neighbour tree (its bark becomes a "gap" colour and our branches are removed).

═══════════════════════════════════════════════════════════════════════════════════════
STEPS IN THIS FILE (one function each)
═══════════════════════════════════════════════════════════════════════════════════════
    1. _sam_area()          SAM 2: trunk points → area of our tree            (the AI step),
                            checked against SegFormer's rough shape, asked again if they disagree
    2. _trunk_colours()     the tree colour from discs on the trunk points
       _gap_colours()       the gap (sky) colour from a ring around the area
    3. _remove_gaps()       inside the area: gap-coloured pixels removed
       _local_contrast()    pixels not clearly darker than the sky right next to them removed
    4. _keep_connected()    only what is connected to the trunk
       _clean_beside_trunk() flat patches beside the lower trunk (ground, snow) removed
    5. _split_structure()   thick parts = structure · thin parts = shoot groups with base and centre
    6. _photo_issues()      no trunk base / cut off at the edge / colours can't be separated

Output: TreeMask (mask, area, structure, shoot groups, mask image, tree share, trunk base,
        kept share, issues, method).
All limits are relative (parameters.py), never fixed pixel counts.
"""
from __future__ import annotations

from functools import lru_cache

import cv2
import numpy as np
import torch
from PIL import Image
from scipy import ndimage
from skimage.graph import MCP_Geometric
from skimage.segmentation import watershed

from . import parameters as P
from .models import ShootGroup, TreeMask, TreeSpot

Colours = list[tuple[np.ndarray, np.ndarray]]      # clusters: (mean Lab colour, inverse covariance)


# ── The step called by main.py ───────────────────────────────────────────────
def outline(image: Image.Image, spot: TreeSpot) -> TreeMask:
    """Run steps 1–6 on the prepared photo.

    Input:   RGB image from photo_prep.py, TreeSpot from tree_locator.py (tree_found must be True)
    Output:  TreeMask
             mask:     bool array, True = trunk and branches (sky gaps removed)
             area:     bool array, SAM 2's area of the tree (for the crown outline)
             structure, shoot_groups: thick parts / chunks of thin growth (see above)
             issues:   photo problems for photo_check.py (via measure.py)
    """
    area = _sam_area(image, spot.trunk_points, spot.shape if P.USE_SAM_CHECK else None)   # 1
    lab = cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2LAB).astype(np.float32)
    tree = _trunk_colours(lab, area, spot.trunk_points)                         # 2
    gap = _gap_colours(lab, area)
    mask = _remove_gaps(lab, area, tree, gap)                                   # 3
    sky_like = _distance(lab.reshape(-1, 3), gap) < _distance(lab.reshape(-1, 3), tree) if gap and tree else None
    mask = _local_contrast(image, mask, spot.trunk_points, None if sky_like is None else sky_like.reshape(mask.shape))
    mask = _keep_connected(mask, spot.trunk_points)                             # 4
    mask = _clean_beside_trunk(mask, spot.trunk_points)
    kept_share = float(mask.sum() / max(1, area.sum()))
    cleaned = bool(gap) and bool(tree) and kept_share >= P.MIN_TREE_IN_AREA
    if not cleaned:
        mask = area
    trunk_base = spot.trunk_points[0]
    structure, groups = _split_structure(mask, area, spot.trunk_points)        # 5
    return TreeMask(
        mask=mask,
        area=area,
        structure=structure,
        shoot_groups=groups,
        image=Image.fromarray((mask * 255).astype(np.uint8)),
        tree_share=float(mask.mean()),
        trunk_base=trunk_base,
        kept_share=round(kept_share, 3),
        cleaned=cleaned,
        issues=_photo_issues(area, trunk_base, cleaned),                         # 6
        method=P.SAM_MODEL.split("/")[-1] + ("+colour" if cleaned else ""),
        foliage=spot.foliage,
    )


# ── 1 · SAM 2: area of our tree ──────────────────────────────────────────────
@lru_cache(maxsize=1)
def _load_sam():
    """Load SAM 2 and its processor once per run of the program (then cached)."""
    from transformers import Sam2Model, Sam2Processor

    return Sam2Processor.from_pretrained(P.SAM_MODEL), Sam2Model.from_pretrained(P.SAM_MODEL).eval()


def _sam_area(image: Image.Image, points: list[tuple[int, int]], shape: np.ndarray | None = None) -> np.ndarray:
    """Outline the object the trunk points are on, and check it against SegFormer's rough shape.

    Input:   RGB image, trunk points (pixels, lowest first), SegFormer's shape of our tree (or None)
    Output:  bool array (H×W), True = inside the tree's area
    How:     1) all trunk points are "part of the object"; of SAM's 3 candidate outlines, take the
                largest that contains the lowest point (the smaller ones are only the trunk or a limb).
             2) check: does it reach as high and as wide as the rough shape (_reach)? SegFormer is
                coarse but often knows roughly how big the tree is. An outline that reaches far
                enough is kept, even if it is much bigger than the shape (SegFormer misses tips and
                sometimes finds only the trunk: it must never shrink SAM's outline).
             3) if it falls short: ask SAM again with more hints: "this too" points on the crown of
                the rough shape, "not this" points on the ground beside the trunk base. A new outline
                is only taken if it reaches far enough and stays mostly inside the rough shape (no
                leak onto a wall or onto trees behind).
             4) if still short: use the rough shape itself (coarse but the right object); the colour
                clean-up then removes the sky inside it.
    """
    processor, model = _load_sam()
    inputs = processor(images=image, return_tensors="pt")
    with torch.no_grad():
        embeddings = model.get_image_embeddings(inputs["pixel_values"])      # the slow part, done once

    def ask(prompt: list[tuple[int, int]], labels: list[int]) -> list[np.ndarray]:
        query = processor(images=image, input_points=[[[list(p) for p in prompt]]],
                          input_labels=[[labels]], return_tensors="pt")
        with torch.no_grad():
            out = model(image_embeddings=embeddings, input_points=query["input_points"],
                        input_labels=query["input_labels"], multimask_output=True)
        masks = processor.post_process_masks(out.pred_masks, query["original_sizes"])[0][0].numpy().astype(bool)
        x, y = points[0]
        return [m for m in masks if m[y, x]] or list(masks)

    first = max(ask(points, [1] * len(points)), key=lambda m: m.sum())
    if shape is None or _reach(first, shape) >= P.SAM_MIN_REACH:
        return first

    near = cv2.dilate(shape.astype(np.uint8), _disc(max(3, round(P.SAM_SHAPE_MARGIN * max(shape.shape))))) > 0
    crown, ground = _hint_points(shape, points)
    labels = [1] * (len(points) + len(crown)) + [0] * len(ground)
    better = [m for m in ask(points + crown + ground, labels)
              if m.any() and (m & near).sum() / m.sum() >= P.SAM_MIN_INSIDE and _reach(m, shape) >= P.SAM_MIN_REACH]
    if better:
        return max(better, key=lambda m: _reach(m, shape))
    radius = max(1, round(P.CLOSE_GAPS_SHARE * max(shape.shape)))
    return cv2.dilate(shape.astype(np.uint8), _disc(radius)) > 0


def _reach(area: np.ndarray, shape: np.ndarray) -> float:
    """How far does the outline reach, compared with SegFormer's rough shape? 0–1.

    The lower of: share of the shape's height and share of its width covered by the outline's
    extent. A trunk-only or half-crown outline scores low. How many of the shape's pixels are
    covered is NOT used: the shape is a filled blob, a good outline of thin branches covers
    only part of it.
    """
    if not shape.any() or not area.any():
        return 0.0
    reach = []
    for axis in (1, 0):
        wanted = np.nonzero(shape.any(axis=axis))[0]
        found = np.nonzero(area.any(axis=axis))[0]
        overlap = min(found.max(), wanted.max()) - max(found.min(), wanted.min())
        reach.append(max(0.0, overlap) / max(1, wanted.max() - wanted.min()))
    return float(min(reach))


def _hint_points(shape: np.ndarray, points: list[tuple[int, int]]) -> tuple[list, list]:
    """Extra hints for SAM: points on the rough shape's crown, and points on the ground.

    crown:   the shape's pixel nearest to four spots in its upper part (top, left, right, middle)
    ground:  left and right of the trunk base, TRUNK_GROUND_OFFSET × tree height away, only where
             the rough shape says there is no tree
    """
    ys, xs = np.nonzero(shape)
    top, bottom, left, right = ys.min(), ys.max(), xs.min(), xs.max()
    height, width = bottom - top, right - left
    spots = [(0.5, 0.12), (0.2, 0.35), (0.8, 0.35), (0.5, 0.4)]
    crown = []
    for fx, fy in spots:
        x, y = left + fx * width, top + fy * height
        k = int(np.argmin((xs - x) ** 2 + (ys - y) ** 2))
        crown.append((int(xs[k]), int(ys[k])))
    base_x, base_y = points[0]
    ground = []
    for side in (-1, 1):
        x = int(base_x + side * P.TRUNK_GROUND_OFFSET * height)
        if 0 <= x < shape.shape[1] and not shape[base_y, x]:
            ground.append((x, base_y))
    return crown, ground


# ── 2 · Tree colour and gap colour ───────────────────────────────────────────
def _trunk_colours(lab: np.ndarray, area: np.ndarray, points: list[tuple[int, int]]) -> Colours:
    """Learn what the tree looks like in this photo: the bark on the trunk.

    Input:   photo in Lab colours, SAM's area, trunk points
    Output:  up to 2 colour groups (light and shaded bark); empty if too few pixels
    How:     a small disc (radius TRUNK_SAMPLE_SHARE of the longer side) on each trunk point, inside
             the area. Fixed small size on purpose: SAM's area can be wide at the base (ground glued
             to the trunk), and a disc sized from it would also learn the ground or the sky.
    """
    radius = max(1, round(P.TRUNK_SAMPLE_SHARE * max(area.shape)))
    discs = np.zeros(area.shape, np.uint8)
    for x, y in points:
        cv2.circle(discs, (x, y), radius, 1, -1)
    pixels = lab[(discs > 0) & area]
    return _clusters(pixels, 2) if len(pixels) >= 20 else []


def _gap_colours(lab: np.ndarray, area: np.ndarray) -> Colours:
    """Learn what the gaps (the sky around and between the branches) look like in this photo.

    Input:   photo in Lab colours, SAM's area
    Output:  up to 3 colour groups, largest first; empty if the ring is too small to learn from
    How:     a ring GAP_RING_SHARE wide just outside the area, above the lowest GAP_SKIP_BOTTOM
             of the tree (the ground next to the trunk is not a gap).
    """
    rows = np.nonzero(area.any(axis=1))[0]
    top, bottom = int(rows.min()), int(rows.max())
    above = np.zeros_like(area)
    above[: int(bottom - P.GAP_SKIP_BOTTOM * (bottom - top))] = True
    radius = max(2, round(P.GAP_RING_SHARE * max(area.shape)))
    ring = (cv2.dilate(area.astype(np.uint8), _disc(radius)) > 0) & ~area & above
    pixels = lab[ring]
    return _clusters(pixels, 3) if len(pixels) >= 50 else []


def _clusters(pixels: np.ndarray, k: int) -> Colours:
    """Split colours into k groups; each group = mean + inverse covariance (its spread).

    Output:  groups sorted largest first
    """
    pixels = np.ascontiguousarray(pixels[:: max(1, len(pixels) // 20000)])               # enough for statistics, fast
    k = min(k, len(pixels))
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0)
    _, labels, _ = cv2.kmeans(pixels, k, None, criteria, 3, cv2.KMEANS_PP_CENTERS)
    labels = labels.ravel()
    result = []
    for i in sorted(range(k), key=lambda i: -(labels == i).sum()):
        group = pixels[labels == i]
        if len(group) < 20:
            continue
        covariance = np.cov(group.T) + np.eye(3) * 4.0             # +4: never treat a colour as exact
        result.append((group.mean(axis=0), np.linalg.inv(covariance)))
    return result


# ── 3 · Remove the gaps ──────────────────────────────────────────────────────
def _remove_gaps(lab: np.ndarray, area: np.ndarray, tree: Colours, gap: Colours) -> np.ndarray:
    """Inside the area, remove pixels that have the gap colour.

    Input:   photo in Lab colours, area, tree and gap colour groups
    Output:  bool array: area minus gap-coloured pixels (= area if a colour could not be learned)
    Rule:    gap if (distance to the nearest gap colour) ≤ GAP_MAX_DISTANCE
             and it is smaller than (distance to the tree colour) − COLOUR_MARGIN
             (distances in each colour's spreads). Everything else stays. Then 1-pixel holes are
             filled, so a branch is never broken by single noisy pixels.
    """
    if not gap or not tree:
        return area
    pixels = lab[area]
    to_gap, to_tree = _distance(pixels, gap), _distance(pixels, tree)
    is_gap = (to_gap <= P.GAP_MAX_DISTANCE) & (to_gap + P.COLOUR_MARGIN < to_tree)
    result = area.copy()
    result[area] = ~is_gap
    # Heal pinholes: single pixels judged "sky" inside a branch (JPEG noise) would break the branch
    # apart in the thickness split. Closing with a 3×3 brush fills them; it stays inside the area.
    healed = cv2.morphologyEx(result.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)) > 0
    return healed & area


def _distance(pixels: np.ndarray, clusters: Colours) -> np.ndarray:
    """For every pixel: distance to the nearest cluster, in that cluster's spreads (Mahalanobis)."""
    best = np.full(len(pixels), np.inf, dtype=np.float32)
    for mean, inverse in clusters:
        d = pixels - mean
        best = np.minimum(best, np.sqrt(np.einsum("ij,jk,ik->i", d, inverse, d)))
    return best


# ── 3b · Local contrast ──────────────────────────────────────────────────────
def _local_contrast(image: Image.Image, mask: np.ndarray, points: list[tuple[int, int]],
                    sky_like: np.ndarray | None = None) -> np.ndarray:
    """Remove the hazy gaps between twigs: compare every pixel with its own surroundings.

    Input:   photo, mask after the sky-colour removal, trunk points, sky_like (True where the colour is
             closer to the sky than to the bark: only such pixels may be removed, so sunlit or mossy
             bark, which is bright but not sky-coloured, stays)
    Output:  mask with pixels removed that are not clearly darker than the sky right next to them
    How:     bark = typical brightness at the trunk points; sky = bright level in a small circle
             around each pixel (CONTRAST_WINDOW). A pixel stays if it is at least CONTRAST_SHARE of
             the way from that sky down to the bark, or about as dark as the bark (thick trunk).
    Only where the surroundings are clearly brighter than the bark (CONTRAST_MIN_GAP): in front of
    a dark fence, snow on branches or a whitewashed trunk the mask is left as it is.
    """
    gray = cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2GRAY).astype(np.float32)
    bark = float(np.median([np.median(gray[max(0, y - 4): y + 5, max(0, x - 4): x + 5]) for x, y in points]))
    window = _disc(max(3, round(P.CONTRAST_WINDOW * max(gray.shape))))
    sky = cv2.GaussianBlur(cv2.morphologyEx(gray, cv2.MORPH_CLOSE, window), (0, 0), 3)
    bright = sky - bark >= P.CONTRAST_MIN_GAP
    keep = (gray < sky - P.CONTRAST_SHARE * (sky - bark)) | (gray <= bark + P.CONTRAST_BARK_MARGIN)
    remove = bright & ~keep
    if sky_like is not None:
        remove &= sky_like
    return mask & ~remove


# ── 4 · Keep what is connected to the trunk ──────────────────────────────────
def _keep_connected(mask: np.ndarray, points: list[tuple[int, int]]) -> np.ndarray:
    """Keep only the parts connected to the trunk.

    Input:   bool mask, trunk points
    Output:  bool mask with isolated specks removed
    How:     shapes are found on a copy with 1-pixel gaps bridged (a twig interrupted by one
             pixel stays connected); the output keeps the original pixels of the trunk's shapes.
    """
    bridged = cv2.dilate(mask.astype(np.uint8), np.ones((3, 3), np.uint8))
    _, parts = cv2.connectedComponents(bridged, connectivity=8)
    keep = {int(parts[y, x]) for x, y in points} - {0}
    return mask & np.isin(parts, list(keep)) if keep else mask


# ── 4b · Beside the trunk, only flat patches = ground ────────────────────────
def _clean_beside_trunk(mask: np.ndarray, points: list[tuple[int, int]]) -> np.ndarray:
    """Remove ground, snow or tufts stuck to the trunk.

    Input:   bool mask, trunk points
    Output:  bool mask without flat patches beside the lower trunk
    Idea:    below the crown a tree is only its trunk. A limb rises (or hangs down from the crown);
             ground stuck to the trunk is a low, flat patch.
    How:     the trunk's width = the typical (25th percentile) width of the run at the trunk, over
             the lowest quarter of the tree; a column TRUNK_CORRIDOR × that width is followed up
             the trunk and always kept. Everything outside it is split into pieces; a piece that
             lies in the lower TRUNK_ZONE of the tree and rises less than LIMB_RISE of the tree's
             height is removed.
    """
    rows = np.nonzero(mask.any(axis=1))[0]
    if not rows.size:
        return mask
    top = int(rows.min())
    base_x, base_y = points[0]
    bottom = int(rows.max())
    height = max(1, bottom - top)

    centres, widths, x = {}, [], base_x
    for y in range(base_y, max(top, base_y - int(P.TRUNK_ZONE * height)), -1):
        columns = np.nonzero(mask[y])[0]
        if columns.size == 0:
            centres[y] = x
            continue
        runs = np.split(columns, np.nonzero(np.diff(columns) > 1)[0] + 1)
        run = min(runs, key=lambda r: 0 if r[0] <= x <= r[-1] else min(abs(r[0] - x), abs(r[-1] - x)))
        middle = (run[0] + run[-1]) / 2
        if not widths or len(run) <= 2 * np.median(widths):          # don't wander into a wide patch
            x = int(round(0.8 * x + 0.2 * middle))
        centres[y] = x
        if base_y - y <= 0.25 * height:
            widths.append(len(run))
    if not widths:
        return mask
    half = max(2.0, P.TRUNK_CORRIDOR * float(np.percentile(widths, 25)) / 2)

    corridor = np.zeros_like(mask)
    zone_top = min(centres)
    for y in range(zone_top, mask.shape[0]):
        centre = centres.get(y, centres[max(centres)])
        corridor[y, max(0, int(centre - half)): int(centre + half) + 1] = True

    outside = mask & ~corridor
    count, parts, stats, _ = cv2.connectedComponentsWithStats(outside.astype(np.uint8), connectivity=8)
    low_line = bottom - P.TRUNK_ZONE * height
    flat = [i for i in range(1, count)
            if stats[i, cv2.CC_STAT_TOP] >= low_line and stats[i, cv2.CC_STAT_HEIGHT] < P.LIMB_RISE * height]
    return mask & ~np.isin(parts, flat)


# ── 5 · Structure and shoot groups ───────────────────────────────────────────
def _split_structure(mask: np.ndarray, area: np.ndarray,
                     points: list[tuple[int, int]]) -> tuple[np.ndarray, list[ShootGroup]]:
    """Split the tree into thick parts (branches) and chunks of thin growth.

    Input:   cleaned mask, SAM's area (for sizes), trunk points
    Output:  (structure, shoot groups)
             structure:     bool array, parts at least MIN_BRANCH_THICKNESS as thick as the trunk
                            (specks smaller than MIN_SHOOT_GROUP_SHARE dropped, loose pieces
                            reconnected along mask pixels, see _reconnect)
             shoot groups:  each connected chunk of the thin rest covering ≥ MIN_SHOOT_GROUP_SHARE
                            of the area, with its base (nearest point to the structure) and centre.
                            One group = one touching patch. Smaller bumps stay part of their branch, so
                            every mask pixel belongs to a branch or a group.
    How:     trunk thickness = largest half-width at the trunk points; an "opening" with a disc of
             MIN_BRANCH_THICKNESS × that size removes everything thinner and leaves thick parts as
             they were (relative to the trunk, so it works for any photo size and distance).
    """
    half_width = cv2.distanceTransform(mask.astype(np.uint8), cv2.DIST_L2, 5)
    trunk_half_width = max(float(half_width[y, x]) for x, y in points)
    radius = max(P.MIN_BRANCH_RADIUS_PX, round(P.MIN_BRANCH_THICKNESS * trunk_half_width))
    opened = cv2.morphologyEx(mask.astype(np.uint8), cv2.MORPH_OPEN, _disc(radius)) > 0
    min_pixels = P.MIN_SHOOT_GROUP_SHARE * max(1, area.sum())
    structure = _drop_specks(opened, min_pixels)       # the mask is already connected to the trunk:
    #                                                    a limb broken apart by the opening stays a limb
    rows = np.nonzero(area.any(axis=1))[0]
    tree_height = float(rows.max() - rows.min()) if rows.size else float(max(mask.shape))
    structure = _reconnect(structure, mask, points, P.MAX_BRIDGE_SHARE * tree_height)

    thin = mask & ~structure
    count, parts = cv2.connectedComponents(thin.astype(np.uint8), connectivity=8)
    to_structure = cv2.distanceTransform((~structure).astype(np.uint8), cv2.DIST_L2, 5)
    structure_ys, structure_xs = np.nonzero(structure)
    groups = []
    parts, count = _split_large(parts, count, structure, P.MAX_CHUNK_SHARE * mask.sum(), P.CROWDED_DISTANCE * tree_height)
    boxes = ndimage.find_objects(parts)
    for i in range(1, count):
        box = boxes[i - 1]
        if box is None:
            continue
        inside = parts[box] == i
        if inside.sum() < min_pixels:                       # a bump on a branch: belongs to that branch
            structure[box] |= inside
            continue
        chunk = np.zeros(mask.shape, bool)
        chunk[box] = inside
        ys, xs = np.nonzero(chunk)
        k = int(np.argmin(to_structure[ys, xs]))                   # the chunk pixel closest to the structure
        base = (int(xs[k]), int(ys[k]))
        if structure_xs.size:                                       # the cut point: on the branch it grows from
            on = int(np.argmin((structure_xs - xs[k]) ** 2 + (structure_ys - ys[k]) ** 2))
            base = (int(structure_xs[on]), int(structure_ys[on]))
        groups.append(ShootGroup(mask=chunk, base=base, centre=(int(xs.mean()), int(ys.mean())),
                                 area_share=float(chunk.sum() / max(1, area.sum())),
                                 tree_share=float(chunk.sum() / max(1, mask.sum()))))
    return structure, groups


def _reconnect(structure: np.ndarray, mask: np.ndarray, points: list[tuple[int, int]],
               max_bridge: float) -> np.ndarray:
    """Join loose structure pieces to the main tree along pixels that are really in the photo.

    Input:   structure (may be broken at thin spots), the full mask (still connected to the trunk),
             trunk points, longest bridge allowed in pixels (MAX_BRIDGE_SHARE × tree height)
    Output:  structure with the bridges added; pieces further away than max_bridge stay loose
             (measure.py counts them as clutter)
    How:     "main" = the structure pieces under the trunk points. From main, find the shortest path
             to every other piece, walking only on mask pixels (nothing is invented). If it is short
             enough, the path (a few pixels wide) becomes structure. Repeated, so pieces further out
             can join over pieces that were just attached.
    """
    walkable = cv2.dilate(mask.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0     # 1-pixel breaks are fine
    costs = np.where(walkable, 1.0, np.inf)
    structure = structure.copy()
    for _ in range(4):
        count, parts = cv2.connectedComponents(structure.astype(np.uint8), connectivity=8)
        main_ids = {int(parts[y, x]) for x, y in points} - {0}
        if not main_ids or count - 1 == len(main_ids):
            break
        main = np.isin(parts, list(main_ids))
        edge = main & ~(cv2.erode(main.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0)
        finder = MCP_Geometric(costs)
        distance, _ = finder.find_costs(np.argwhere(edge), max_cumulative_cost=max_bridge)
        paths = np.zeros(mask.shape, np.uint8)
        for i in range(1, count):
            if i in main_ids:
                continue
            ys, xs = np.nonzero(parts == i)
            k = int(np.argmin(distance[ys, xs]))
            if distance[ys[k], xs[k]] <= max_bridge:
                for y, x in finder.traceback((ys[k], xs[k])):
                    paths[y, x] = 1
        if not paths.any():
            break
        structure |= (cv2.dilate(paths, np.ones((3, 3), np.uint8)) > 0) & walkable
    return structure


def _split_large(parts: np.ndarray, count: int, structure: np.ndarray,
                 limit: float, spacing: float) -> tuple[np.ndarray, int]:
    """Split chunks that would remove too much of the tree.

    Input:   labelled thin parts (0 = none), number of labels incl. 0, structure, largest chunk size
             in pixels, distance within which two joins count as one
    Output:  (labels, count) where an oversized chunk is divided by where it joins the branches:
             each of its pixels goes to the nearest join, walking only inside the chunk
    A chunk with a single join can't be split; it stays, and may only be marked 🟡.
    """
    parts = parts.copy()
    reach = max(1, round(spacing / 2))
    touching = cv2.dilate(structure.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    boxes = ndimage.find_objects(parts)
    for i in range(1, count):
        box = boxes[i - 1]
        if box is None:
            continue
        inside = parts[box] == i
        if inside.sum() <= limit:
            continue
        contact = (inside & touching[box]).astype(np.uint8)
        joins, join_count = ndimage.label(cv2.dilate(contact, _disc(reach)) > 0, structure=np.ones((3, 3)))
        if join_count < 2:
            continue
        pieces = watershed(np.zeros(inside.shape), markers=joins * inside, mask=inside, connectivity=2)
        view = parts[box]
        for k in range(2, join_count + 1):
            view[pieces == k] = count + k - 2
        count += join_count - 1
    return parts, count


def _drop_specks(mask: np.ndarray, min_pixels: float) -> np.ndarray:
    """Remove separate pieces smaller than min_pixels."""
    count, parts, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=8)
    keep = [i for i in range(1, count) if stats[i, cv2.CC_STAT_AREA] >= min_pixels]
    return np.isin(parts, keep)


# ── 6 · Photo problems seen here ─────────────────────────────────────────────
def _photo_issues(area: np.ndarray, trunk_base: tuple[int, int], cleaned: bool) -> list[str]:
    """Problems the user can fix with another photo (keys of texts.QUALITY_ISSUES).

    no_trunk_base:             the trunk base is in the upper part of the photo (tree cut off below)
    touches_edge:              the tree's area touches the top, left or right edge (EDGE_MARGIN);
                               only a warning: the plan treats the tree as ending at the edge
    branches_like_background:  branches can't be told apart from the sky (clean-up skipped)
    """
    h, w = area.shape
    issues = []
    if trunk_base[1] < P.TRUNK_BASE_MIN_Y * h:
        issues.append("no_trunk_base")
    margin_x, margin_y = max(1, round(P.EDGE_MARGIN * w)), max(1, round(P.EDGE_MARGIN * h))
    if area[:margin_y].any() or area[:, :margin_x].any() or area[:, -margin_x:].any():
        issues.append("touches_edge")
    if not cleaned:
        issues.append("branches_like_background")
    return issues


def _disc(radius: int) -> np.ndarray:
    """Round brush of the given radius, used to grow a mask."""
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * radius + 1, 2 * radius + 1))

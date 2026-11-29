"""Step 3 · Locate tree: photo → where our tree is (trunk points) + what the photo looks like (foliage).

Called once by main.py:   spot = tree_locator.locate(image)

No outline is made here; that is step 5 (tree_outline.py). This step answers two questions:
  1. WHICH tree is ours, and where exactly is its trunk?   → points for SAM 2
  2. Is the tree bare, leafy or in bloom?                   → for leaf_check.py

═══════════════════════════════════════════════════════════════════════════════════════
WHY TWO MODELS (tested on 28 photos, tests/realtests/results/vlm_sam/report.md)
═══════════════════════════════════════════════════════════════════════════════════════
• SegFormer (pixel labels, ~1.5 s) finds tree SHAPES. Its outline is too coarse for branches,
  but a point taken from inside its shape lands exactly ON the trunk: the best prompt for SAM 2
  (better in 13 of 28 photos, worse in 1).
• Qwen2.5-VL 3B (vision-language model via Ollama, ~25 s) understands the scene: "the fruit tree
  in front", "in bloom". Its labels were right on 28 of 28 photos, but its trunk point is only
  roughly right (often a few pixels beside the trunk), so it is used to CHOOSE among SegFormer's
  shapes, not to point SAM 2 directly.

So: Qwen's rough position picks the shape (fixes a bush or a neighbour tree being chosen),
SegFormer's pixels give the exact trunk points.

How SegFormer works: a pre-trained network (NVIDIA, trained on ADE20K: ~25,000 hand-labelled
photos, 150 classes) gives every pixel a class ("tree", "sky", "grass", …). The photo is resized
to 512×512, the network scores each cell of a 128×128 grid for all 150 classes, we scale the
scores back to the photo and take the best class per pixel. "tree" pixels = tree, all else = not.

How Qwen is asked: the photo is resized to about VLM_IMAGE_PIXELS with both sides multiples
of 28 (then Qwen's coordinates match the image exactly; it enlarges smaller images internally),
sent with texts.VLM_PROMPT to the local Ollama server, temperature 0 (same photo → same answer),
JSON output enforced. If Ollama is not running or does not answer in VLM_TIMEOUT_S, the step goes
on with SegFormer alone: foliage = None ("could not be checked"), the plan is less certain.

═══════════════════════════════════════════════════════════════════════════════════════
STEPS IN THIS FILE (one function each)
═══════════════════════════════════════════════════════════════════════════════════════
    1. _tree_shapes()    SegFormer: photo → separate tree shapes            (the pixel AI)
    2. _ask_vlm()        Qwen: photo → tree found?, rough trunk point, foliage   (the scene AI)
    3. _pick_shape()     the shape nearest Qwen's point (or: the lowest-reaching one)
    4. _trunk_points()   TRUNK_POINTS points up the middle of that shape's trunk

Output: TreeSpot (tree found, trunk points, chosen shape, foliage, method, Qwen's answer + time).
All limits are relative to the photo size (parameters.py), never fixed pixel counts.
"""
from __future__ import annotations

import base64
import io
import json
import math
import time
import urllib.error
import urllib.request
from functools import lru_cache

import cv2
import numpy as np
import torch
from PIL import Image

from . import parameters as P
from . import texts
from .models import TreeSpot

FOLIAGE_LABELS = ("bare", "partly_leafy", "leafy", "in_bloom")


# ── The step called by main.py ───────────────────────────────────────────────
def locate(image: Image.Image) -> TreeSpot:
    """Run steps 1–4 on the prepared photo.

    Input:   RGB image from photo_prep.py
    Output:  TreeSpot
             tree_found:    False if SegFormer finds no tree shape, or Qwen says there is no fruit tree
             trunk_points:  pixels on our trunk, lowest first (empty if no tree)
             shape:         SegFormer's rough shape of the chosen tree (bool array)
             foliage:       "bare" · "partly_leafy" · "leafy" · "in_bloom", or None (not checked)
             method:        "qwen+segformer" or "segformer"
    """
    shapes = _tree_shapes(image)                                   # 1
    answer, raw, seconds = _ask_vlm(image)                         # 2
    foliage = answer.get("foliage") if answer else None
    foliage = foliage if foliage in FOLIAGE_LABELS else None
    method = "qwen+segformer" if answer else "segformer"

    if not shapes or (answer and answer.get("tree_found") is False):
        return TreeSpot(tree_found=False, trunk_points=[], shape=None, foliage=foliage,
                        method=method, vlm_answer=raw, vlm_seconds=seconds)

    shape = _pick_shape(shapes, answer.get("trunk_point") if answer else None)    # 3
    return TreeSpot(tree_found=True, trunk_points=_trunk_points(shape), shape=shape,      # 4
                    foliage=foliage, method=method, vlm_answer=raw, vlm_seconds=seconds)


# ── 1 · SegFormer: tree shapes ───────────────────────────────────────────────
@lru_cache(maxsize=1)
def _load_segformer():
    """Load SegFormer once per run of the program (a few seconds; then cached).

    Output:  (processor, model, tree class ids). Class names are looked up in the model itself.
    """
    from transformers import SegformerForSemanticSegmentation, SegformerImageProcessor

    processor = SegformerImageProcessor.from_pretrained(P.SEGMENTATION_MODEL)
    model = SegformerForSemanticSegmentation.from_pretrained(P.SEGMENTATION_MODEL).eval()
    by_name = {name.strip().lower(): int(i) for i, name in model.config.id2label.items()}
    return processor, model, [by_name[n] for n in P.TREE_CLASSES if n in by_name]


def _tree_shapes(image: Image.Image) -> list[np.ndarray]:
    """Which pixels look like tree, split into separate shapes.

    Input:   RGB image (W×H)
    Output:  list of bool arrays (H×W), one per shape covering ≥ MIN_TREE_PART_SHARE of the photo
    How:     SegFormer labels every pixel → "tree" pixels → small gaps closed (CLOSE_GAPS_SHARE)
             so a trunk broken by a few pixels stays one shape → connected shapes.
    """
    processor, model, tree_ids = _load_segformer()
    inputs = processor(images=image, return_tensors="pt")
    with torch.no_grad():                                          # only predicting, not learning
        logits = model(**inputs).logits                            # 1 × 150 × 128 × 128
    logits = torch.nn.functional.interpolate(
        logits, size=(image.height, image.width), mode="bilinear", align_corners=False)
    is_tree = np.isin(logits.argmax(dim=1)[0].numpy(), tree_ids).astype(np.uint8)

    radius = max(1, round(P.CLOSE_GAPS_SHARE * max(is_tree.shape)))
    is_tree = cv2.morphologyEx(is_tree, cv2.MORPH_CLOSE, _disc(radius))
    count, parts, stats, _ = cv2.connectedComponentsWithStats(is_tree, connectivity=8)
    min_area = P.MIN_TREE_PART_SHARE * is_tree.size
    return [parts == i for i in range(1, count) if stats[i, cv2.CC_STAT_AREA] >= min_area]


# ── 2 · Qwen2.5-VL: tree found?, rough trunk point, foliage ──────────────────
def _ask_vlm(image: Image.Image) -> tuple[dict | None, str | None, float]:
    """Ask Qwen2.5-VL (local, via Ollama) about the photo.

    Input:   RGB image (W×H)
    Output:  (answer, raw text, seconds)
             answer: {"tree_found": bool, "trunk_point": [x, y] in photo pixels, "foliage": label},
                     or None if Ollama is not reachable, too slow, or the answer is not JSON
    Why None instead of an error: the plan can still be made without Qwen (SegFormer picks the
             tree, foliage is "not checked" and results are less certain). main.py logs the method.
    """
    w, h = image.size
    scale = math.sqrt(P.VLM_IMAGE_PIXELS / (w * h))
    sent_w, sent_h = max(28, round(w * scale / 28) * 28), max(28, round(h * scale / 28) * 28)
    buffer = io.BytesIO()
    image.resize((sent_w, sent_h), Image.LANCZOS).save(buffer, "JPEG", quality=92)
    body = json.dumps({
        "model": P.VLM_MODEL,
        "prompt": texts.VLM_PROMPT.format(width=sent_w, height=sent_h),
        "images": [base64.b64encode(buffer.getvalue()).decode()],
        "stream": False, "format": "json", "options": {"temperature": 0},
    }).encode()

    started = time.perf_counter()
    try:
        request = urllib.request.Request(P.VLM_URL, body, {"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=P.VLM_TIMEOUT_S) as response:
            raw = json.load(response)["response"]
        answer = json.loads(raw)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, KeyError):
        return None, None, time.perf_counter() - started
    seconds = time.perf_counter() - started

    point = answer.get("trunk_point")                              # back to photo pixels, if usable
    try:
        x, y = point
        x, y = int(x * w / sent_w), int(y * h / sent_h)
        answer["trunk_point"] = (x, y) if 0 <= x < w and 0 <= y < h else None
    except (TypeError, ValueError):
        answer["trunk_point"] = None
    return answer, raw, seconds


# ── 3 · Which shape is our tree ──────────────────────────────────────────────
def _pick_shape(shapes: list[np.ndarray], point: tuple[int, int] | None) -> np.ndarray:
    """Choose our tree among SegFormer's shapes.

    Input:   tree shapes, Qwen's rough trunk point (or None)
    Output:  the chosen shape
    Rule:    with a point: the shape nearest to it (distance 0 if the point is inside);
             without: the shape whose lowest pixel is lowest in the photo, then the larger one
             (photos are taken standing in front of the tree, so its trunk reaches down furthest).
    """
    if point is not None:
        x, y = point

        def distance(shape: np.ndarray) -> float:
            if shape[y, x]:
                return 0.0
            return float(cv2.distanceTransform((~shape).astype(np.uint8), cv2.DIST_L2, 3)[y, x])

        return min(shapes, key=distance)

    def lowest_then_largest(shape: np.ndarray) -> tuple[int, int]:
        rows = np.nonzero(shape.any(axis=1))[0]
        return int(rows.max()), int(shape.sum())

    return max(shapes, key=lowest_then_largest)


# ── 4 · Points on the trunk ──────────────────────────────────────────────────
def _trunk_points(shape: np.ndarray) -> list[tuple[int, int]]:
    """TRUNK_POINTS points up the middle of the trunk, lowest first.

    Input:   chosen tree shape (bool array)
    Output:  pixel points, spread over the lowest TRUNK_POINTS_SPAN of the shape's height
    How:     on each chosen row, take the run of shape pixels closest to the previous point
             (on the first row: closest to the middle of the whole shape, i.e. under the crown;
             a bush or a ground patch beside the trunk can be wider than the trunk) and use its
             middle. Starting 5 % above the lowest pixel avoids ground glued to the trunk base.
    Why several points: with one point SAM 2 often outlines only the trunk; points up the
             trunk tell it the object is the tree.
    """
    rows = np.nonzero(shape.any(axis=1))[0]
    top, bottom = int(rows.min()), int(rows.max())
    height = bottom - top
    middle = float(np.median(np.nonzero(shape)[1]))                # x of the shape's mass
    points: list[tuple[int, int]] = []
    for share in np.linspace(0.05, P.TRUNK_POINTS_SPAN, P.TRUNK_POINTS):
        y = int(bottom - share * height)
        columns = np.nonzero(shape[y])[0]
        if columns.size == 0:
            continue
        runs = np.split(columns, np.nonzero(np.diff(columns) > 1)[0] + 1)
        near = points[-1][0] if points else middle
        run = min(runs, key=lambda r: abs((r[0] + r[-1]) / 2 - near))
        points.append((int((run[0] + run[-1]) // 2), y))
    return points


def _disc(radius: int) -> np.ndarray:
    """Round brush of the given radius, used to close a mask."""
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * radius + 1, 2 * radius + 1))

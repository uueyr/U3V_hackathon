"""Step 3 · Find tree (AI): photo → tree mask + leaf score.

Called once by main.py:   mask = tree_finder.find_tree(image)

═══════════════════════════════════════════════════════════════════════════════════════
HOW SEGFORMER WORKS (the "AI sees the tree" part)
═══════════════════════════════════════════════════════════════════════════════════════
SegFormer is a pre-trained neural network for SEMANTIC SEGMENTATION: it gives every single
pixel of a photo a label saying what it shows ("tree", "sky", "grass", "house", …).

1. What it learned
   It was trained by NVIDIA on ADE20K: ~25,000 everyday indoor and outdoor photos in which
   people outlined every object by hand, with 150 classes. From those examples it learned
   what trees, sky, ground, buildings, fences, people … look like, including their shape
   and their surroundings, not just their colour. We use it as it is: no training on our side.

2. What happens to our photo
   a) Preparation:   the image processor resizes the photo to 512×512 and normalises the
                     colours the way the model saw them during training.
   b) Encoder:       the network cuts the image into small overlapping patches and looks at
                     them at four zoom levels (fine details → large areas). At every level it
                     uses "attention": each patch compares itself with the others, so a dark
                     line next to a crown can be recognised as a branch because of what is
                     around it. This is the "Transformer" part (SegFormer = Segmentation Transformer).
   c) Decoder:       a small head combines the four levels into one map of 128×128 cells,
                     each with 150 scores ("logits"), one per class: how much it looks like
                     a tree, like sky, like grass, …
   d) Our code:      scales that score map back up to the photo's size and, for every pixel,
                     picks the class with the highest score → a label for every pixel.

3. Size and speed
   SegFormer-B2: ~25 million learned numbers (~110 MB), about 1–3 s per photo on a laptop
   CPU. B0 is smaller and faster, B5 bigger and sharper (parameters.SEGMENTATION_MODEL).
   Downloaded automatically from Hugging Face on first use, then cached on disk.

═══════════════════════════════════════════════════════════════════════════════════════
WHY WE USE IT THIS WAY (quick answers)
═══════════════════════════════════════════════════════════════════════════════════════
• Why SegFormer, not a simple colour rule (thresholding)?
  Real photos have ground, houses, fences and other trees behind the tree. A colour rule
  can't tell them apart from our tree; SegFormer knows "grass", "house", "fence" as classes.
• Why not keep only the "tree" class?
  The model learned trees mostly WITH leaves. Thin bare twigs are sometimes labelled as
  something else ("plant", nothing clear). So we keep "tree" plus "unclear" pixels that sit
  right next to tree pixels, and only remove what is clearly sky or clearly background.
• Why keep only one shape?
  Other trees are also "tree". Our tree is the shape whose trunk reaches lowest in the photo
  (photos are taken standing in front of the tree). Separate trees are dropped; trees that
  overlap ours can't be split from one photo, so measure.py gives a clutter score and the
  app asks for a better photo if needed.
• Why can it be changed easily?
  All class lists and limits are in parameters.py. If the rule doesn't work on real photos,
  only those settings (or _build_mask) need to change; main.py and later steps stay the same.

═══════════════════════════════════════════════════════════════════════════════════════
STEPS IN THIS FILE (one function each)
═══════════════════════════════════════════════════════════════════════════════════════
    1. _load_model()      load SegFormer once (cached)          → processor, model, class ids
    2. _label_pixels()    photo → one class label per pixel     (the AI step)
    3. _build_mask()      labels → tree / not tree              (tree + unclear-near-tree − sky − background)
    4. _close_gaps()      join thin branches broken into pieces
    5. _select_tree()     keep only our tree (lowest-reaching large shape)
    6. _leaf_score()      share of green pixels in the tree     (for leaf_check.py)
    7. _mask_image()      black/white picture of the mask       (saved as mask.png)

Output: TreeMask (mask, mask image, tree share of the photo, leaf score, method name).
All limits are relative to the photo size (parameters.py), never fixed pixel counts.
"""
from __future__ import annotations

from functools import lru_cache

import cv2
import numpy as np
import torch
from PIL import Image

from . import parameters as P
from .models import TreeMask


# ── The step called by main.py ───────────────────────────────────────────────
def find_tree(image: Image.Image) -> TreeMask:
    """Run steps 1–7 on the prepared photo.

    Input:   RGB image from photo_prep.py
    Output:  TreeMask
             mask:        numpy bool array, same size as the photo, True = our tree
             image:       black/white PIL picture of the mask (for mask.png)
             tree_share:  share of the photo covered by our tree (0–1)
             leaf_score:  share of our tree's pixels that look like leaves (0 = bare, 1 = full)
             method:      which model produced it, for the log
    """
    labels = _label_pixels(image)                      # 1 + 2  (the AI step)
    mask = _build_mask(labels)                         # 3
    mask = _close_gaps(mask)                           # 4
    mask = _select_tree(mask)                          # 5
    return TreeMask(
        mask=mask,
        image=_mask_image(mask),                       # 7
        tree_share=float(mask.mean()),
        leaf_score=_leaf_score(image, mask),           # 6
        method=P.SEGMENTATION_MODEL.split("/")[-1],
    )


# ── 1 · Load the model (once) ────────────────────────────────────────────────
@lru_cache(maxsize=1)
def _load_model():
    """Load SegFormer and its image processor, once per run of the program.

    Input:   nothing (model name from parameters.SEGMENTATION_MODEL)
    Output:  (processor, model, ids) where ids maps our groups to SegFormer class numbers:
             {"tree": {4, 72}, "sky": {2}, "background": {9, 13, …}}
    Why:     loading takes a few seconds; doing it once means every later photo is fast.
             Class names are looked up in the model itself, so a different ADE20K model
             works without code changes.
    """
    from transformers import SegformerForSemanticSegmentation, SegformerImageProcessor

    processor = SegformerImageProcessor.from_pretrained(P.SEGMENTATION_MODEL)
    model = SegformerForSemanticSegmentation.from_pretrained(P.SEGMENTATION_MODEL).eval()
    by_name = {name.strip().lower(): int(i) for i, name in model.config.id2label.items()}

    def ids(names):
        return {by_name[n] for n in names if n in by_name}

    groups = {"tree": ids(P.TREE_CLASSES), "sky": ids(P.SKY_CLASSES), "background": ids(P.BACKGROUND_CLASSES)}
    return processor, model, groups


# ── 2 · Label every pixel (the AI step) ──────────────────────────────────────
def _label_pixels(image: Image.Image) -> np.ndarray:
    """Ask SegFormer what every pixel shows.

    Input:   RGB image (W×H)
    Output:  numpy int array (H×W): a SegFormer class number for every pixel (4 = tree, 2 = sky, …)
    How:     processor → 512×512 normalised tensor; model → 150 scores per cell of a 128×128 map;
             scale the scores back to H×W (smoothly, "bilinear"); take the best class per pixel.
    """
    processor, model, _ = _load_model()
    inputs = processor(images=image, return_tensors="pt")
    with torch.no_grad():                                          # only predicting, not learning
        logits = model(**inputs).logits                            # shape: 1 × 150 × 128 × 128
    logits = torch.nn.functional.interpolate(
        logits, size=(image.height, image.width), mode="bilinear", align_corners=False)
    return logits.argmax(dim=1)[0].numpy()


# ── 3 · Labels → tree / not tree ─────────────────────────────────────────────
def _build_mask(labels: np.ndarray) -> np.ndarray:
    """Decide for every pixel whether it belongs to a tree.

    Input:   class number per pixel
    Output:  bool array, True = tree
    Rule:    tree pixels
             + "unclear" pixels (not sky, not background) that lie right next to tree pixels
               (within NEAR_TREE_SHARE of the photo's longer side)
    Why:     ground, buildings and sky are removed for sure; thin bare twigs that the model
             labelled as something unclear are kept when they touch the tree.
    """
    _, _, groups = _load_model()
    is_tree = np.isin(labels, list(groups["tree"]))
    is_sky = np.isin(labels, list(groups["sky"]))
    is_background = np.isin(labels, list(groups["background"]))
    unclear = ~(is_tree | is_sky | is_background)

    radius = max(1, round(P.NEAR_TREE_SHARE * max(labels.shape)))
    near_tree = cv2.dilate(is_tree.astype(np.uint8), _disc(radius)) > 0
    return is_tree | (unclear & near_tree)


# ── 4 · Close small gaps ─────────────────────────────────────────────────────
def _close_gaps(mask: np.ndarray) -> np.ndarray:
    """Join thin branches that the mask broke into pieces.

    Input:   bool mask
    Output:  bool mask with gaps up to CLOSE_GAPS_SHARE of the longer side filled
    Why:     a thin twig that is interrupted for a few pixels would otherwise become a separate
             shape and be thrown away in step 5, or split into two branches in measure.py.
    """
    radius = max(1, round(P.CLOSE_GAPS_SHARE * max(mask.shape)))
    closed = cv2.morphologyEx(mask.astype(np.uint8), cv2.MORPH_CLOSE, _disc(radius))
    return closed > 0


# ── 5 · Keep only our tree ───────────────────────────────────────────────────
def _select_tree(mask: np.ndarray) -> np.ndarray:
    """Keep the one shape that is our tree.

    Input:   bool mask that may contain several separate shapes (other trees, bushes, poles)
    Output:  bool mask with only our tree (all False if nothing large enough was found;
             photo_check.py then asks for a retake)
    Rule:    among shapes covering at least MIN_TREE_PART_SHARE of the photo, take the one
             whose lowest pixel is lowest in the photo (the trunk reaches down to the ground
             in front of the photographer); if two reach equally low, the larger one.
    """
    count, parts, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=8)
    min_area = P.MIN_TREE_PART_SHARE * mask.size
    best, best_key = 0, None
    for i in range(1, count):                                      # 0 is the "not tree" area
        x, y, w, h, area = stats[i]
        if area < min_area:
            continue
        key = (y + h, area)                                        # lowest point first, then size
        if best_key is None or key > best_key:
            best, best_key = i, key
    return parts == best if best else np.zeros_like(mask, dtype=bool)


# ── 6 · Leaf score ───────────────────────────────────────────────────────────
def _leaf_score(image: Image.Image, mask: np.ndarray) -> float:
    """How leafy is the tree?

    Input:   RGB photo + our tree mask
    Output:  0–1, share of the tree's pixels whose colour is green (0 = bare, 1 = full of leaves)
    How:     convert to HSV (hue = position on the colour wheel, saturation = how colourful,
             value = how bright); a pixel is "leaf" if its hue is in LEAF_HUE_RANGE and it is
             colourful and bright enough. Brown bark and grey branches are not.
    Why:     leaf_check.py decides with this number whether the branches can be seen at all.
    """
    if not mask.any():
        return 0.0
    hsv = cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2HSV)       # OpenCV: H 0–179, S and V 0–255
    hue = hsv[..., 0].astype(float) * 2                            # → degrees 0–358
    sat = hsv[..., 1] / 255.0
    val = hsv[..., 2] / 255.0
    lo, hi = P.LEAF_HUE_RANGE
    green = (hue >= lo) & (hue <= hi) & (sat >= P.LEAF_MIN_SATURATION) & (val >= P.LEAF_MIN_BRIGHTNESS)
    return float((green & mask).sum() / mask.sum())


# ── 7 · Picture of the mask ──────────────────────────────────────────────────
def _mask_image(mask: np.ndarray) -> Image.Image:
    """Black/white picture of the mask (white = tree), saved as mask.png by main.py.

    Why:  the quickest way to see what the AI found when a plan looks wrong.
    """
    return Image.fromarray((mask * 255).astype(np.uint8))           # 2-D uint8 → greyscale ("L")


def _disc(radius: int) -> np.ndarray:
    """Round brush of the given radius, used to grow (dilate) or close a mask."""
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * radius + 1, 2 * radius + 1))

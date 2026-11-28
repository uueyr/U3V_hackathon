"""PruneGuide parameters: every number the app uses, in one place for quick fixes.

Change a value here and restart the app; no other code needs to change.
Each value says where it comes from: a guide passage id from data/knowledge.csv,
or "tuned" (adjust on test photos).

RULE: no pixel values. Every parameter is relative, so it works for any photo size
and any distance from the tree:
  - lengths and distances → share of the tree's height    (0.05 = 5 % of tree height)
  - thickness             → share of the trunk's thickness (0.40 = 40 % of the trunk)
  - areas                 → share of the photo or crown    (0.10 = 10 % of the photo)
  - angles                → degrees (already independent of size)
  - counts                → plain numbers
"""

# ── Photo checks ──────────────────────────────────────────────────────────────
# Leaf score = share of the tree crown covered by leaves (0 = bare, 1 = full).
LEAF_SHARE_BARE = 0.15          # tuned · below this: bare tree, normal plan
LEAF_SHARE_MAX = 0.40           # tuned · above this: too leafy, ask for a photo after leaf fall
#                                 between the two: partly leafy, we still try (results less certain)
PARTLY_LEAFY_CONFIDENCE = 0.8   # tuned · detection confidence is multiplied by this on partly leafy photos

# Clutter score = how busy the background behind the crown is (0 = clean sky, 1 = hopeless).
CLUTTER_CLEAN = 0.2             # tuned · below this: normal plan
CLUTTER_MAX = 0.5               # tuned · above this: busy background, ask for a retake
#                                 between the two: some clutter, we still try (affected branches less certain)
CLUTTERED_CONFIDENCE = 0.8      # tuned · confidence multiplier for branches near the busy area
MAX_CROWN_WIDTH_RATIO = 1.5     # tuned · crown wider than 1.5 × tree height → probably merged with another tree
MAX_DETACHED_SHARE = 0.15       # tuned · share of tree pixels not connected to our trunk

# Photo preparation (photo_prep.py). Pixel sizes here only set the processing size,
# they are never used for decisions.
MAX_PHOTO_SIDE = 1500           # longer side after shrinking; larger photos are shrunk, smaller ones kept
MIN_PHOTO_SIDE = 600            # longer side below this → too little detail, ask for a larger photo
ALLOWED_FORMATS = ("JPEG", "PNG", "HEIF", "WEBP")   # HEIF = iPhone photos (.heic), via pillow-heif

# Quality check: when a photo is not usable and the user is asked to retake it
MIN_BRANCHES = 5                # tuned · fewer detected branches → retake
MIN_TREE_SHARE = 0.10           # tuned · tree covers less than 10 % of the photo → retake
MAX_TREE_SHARE = 0.90           # tuned · tree covers more than 90 % → retake
EDGE_MARGIN = 0.02              # tuned · tree touching the photo edge (top/left/right) → retake

# ── Season ────────────────────────────────────────────────────────────────────
USE_TODAY_FOR_SEASON = True     # season comes from today's date; user can change it to plan ahead
SEASON_BY_MONTH = {             # northern hemisphere
    12: "winter", 1: "winter", 2: "winter",
    3: "spring", 4: "spring", 5: "spring",
    6: "summer", 7: "summer", 8: "summer",
    9: "autumn", 10: "autumn", 11: "autumn",
}

# ── Rules: main thresholds ────────────────────────────────────────────────────
WATER_SPROUT_MAX_DEG = 20       # tuned · guides give no number (nebraska_p8_water_sprouts)
HANGING_MIN_DEG = 110           # tuned · ohio_p13_downward_branches, pnw_p17_downward_branches_2
NARROW_FORK_DEG = 45            # nebraska_p6_narrow_crotch, pnw_p2_narrow_crotch
INWARD_MIN_SHARE = 0.10         # tuned · tip this much closer to the trunk axis than the base
CROSSING_DEFAULT = "yellow"     # a 2D photo can't show depth; red only when obvious
PROTECT_MAIN_LIMBS = True       # trunk, leader and main limbs are never automatically red
MAIN_LIMB_MIN_THICKNESS = 0.40  # tuned · thicker than 40 % of the trunk = main limb
TWIG_MAX_LENGTH = 0.05          # tuned · shorter than 5 % of tree height = twig, ignored
MAX_TILT_CORRECTION_DEG = 5     # tuned · trunk tilt up to this = phone tilt → corrected; more = tree leans → not corrected, angles less certain

# ── Not too much in one year ──────────────────────────────────────────────────
MAX_REMOVAL_SHARE = 1 / 3       # nebraska_p8_removal_limit_2
MAX_LARGE_CUTS = 3              # nebraska_p8_narrow_crotch

# ── Cut certainty ─────────────────────────────────────────────────────────────
CERTAINTY_COMBINE = "lowest"    # "lowest" of the three factors, or "multiply"
RED_FROM = 0.75                 # certainty ≥ 75 % → red
YELLOW_FROM = 0.40              # 40–75 % → yellow, below → green
VIEW_RELIABILITY_CLEAR = 0.9    # depth-dependent rule, clear case
VIEW_RELIABILITY_AMBIGUOUS = 0.7

# ── Borderline bands (inside the band → yellow with a proposed action) ────────
WATER_SPROUT_BAND_DEG = 3       # tuned
INWARD_BAND = 0.05              # tuned
NARROW_FORK_BAND_DEG = 5        # tuned
HANGING_BAND_DEG = 10           # tuned

# ── Secondary checks for borderline cases (share of tree height) ──────────────
CROWDED_DISTANCE = 0.05         # tuned
FREE_SPACE_DISTANCE = 0.12      # tuned
TOUCH_DISTANCE = 0.01           # tuned
SHADE_DISTANCE = 0.08           # tuned
THIN_RATIO = 0.3                # tuned · thinner than 30 % of its parent
CENTRE_CROWDED_COUNT = 4        # tuned

# ── Cut marks ─────────────────────────────────────────────────────────────────
CUT_OFFSET_SHARE = 0.03         # tuned · cut mark this far from the fork (outside the collar)

# ── Walk-through ──────────────────────────────────────────────────────────────
MAX_YELLOWS_IN_WALKTHROUGH = None   # None = show all

# ── Models ────────────────────────────────────────────────────────────────────
SEGMENTATION_MODEL = "nvidia/segformer-b2-finetuned-ade-512-512"   # Tree Finder AI (tree_finder.py)

# ── Tree Finder (tree_finder.py) ──────────────────────────────────────────────
# Class names are SegFormer's ADE20K labels (lower case).
TREE_CLASSES = ("tree", "palm")                 # always kept as tree
SKY_CLASSES = ("sky",)                          # always removed
BACKGROUND_CLASSES = (                          # always removed: ground, buildings, objects behind the tree
    "grass", "earth", "field", "road", "sidewalk", "path", "floor", "sand",
    "water", "sea", "river", "mountain", "hill", "rock",
    "building", "house", "skyscraper", "wall", "fence", "railing",
    "car", "person",
)
#   Every other class ("plant", "flower", "pole", …) counts as "unclear": kept only right next to
#   tree pixels, because thin bare twigs are sometimes labelled as something else.
NEAR_TREE_SHARE = 0.02          # tuned · "right next to" = within 2 % of the photo's longer side
CLOSE_GAPS_SHARE = 0.004        # tuned · close gaps up to 0.4 % of the longer side (broken thin branches)
MIN_TREE_PART_SHARE = 0.01      # tuned · a separate shape must cover ≥ 1 % of the photo to count as a tree

# Leaf score: a tree pixel counts as "leaf" if its colour is green enough (HSV colour space)
LEAF_HUE_RANGE = (60, 170)      # degrees on the colour wheel: yellow-green … blue-green
LEAF_MIN_SATURATION = 0.20      # 0 = grey, 1 = pure colour; bark and grey sky are below this
LEAF_MIN_BRIGHTNESS = 0.15      # very dark pixels are ignored (shadows)
LLM_MODEL = "qwen2.5:7b"        # via Ollama
LLM_TIMEOUT_S = 20

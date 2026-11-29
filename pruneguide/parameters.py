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
# Foliage comes from Qwen2.5-VL as a label (tree_locator.py → leaf_check.py):
#   bare → normal plan · partly_leafy → we still try, results less certain · leafy / in_bloom → stop
PARTLY_LEAFY_CONFIDENCE = 0.8   # tuned · detection confidence is multiplied by this on partly leafy photos
UNCHECKED_CONFIDENCE = 0.8      # tuned · same, when the foliage could not be checked (Qwen not reachable)

# Clutter score = how busy the background behind the crown is (0 = clean sky, 1 = hopeless).
CLUTTER_CLEAN = 0.2             # tuned · below this: normal plan
CLUTTER_MAX = 0.5               # tuned · above this: busy background, ask for a retake
#                                 between the two: some clutter, we still try (affected branches less certain)
CLUTTERED_CONFIDENCE = 0.8      # tuned · confidence multiplier for branches near the busy area
MAX_CROWN_WIDTH_RATIO = 1.5     # tuned · crown wider than 1.5 × tree height → probably merged with another tree
MAX_DETACHED_SHARE = 0.15       # tuned · share of tree pixels not connected to our trunk

# Photo preparation (photo_prep.py). Pixel sizes here only set the processing size,
# they are never used for decisions.
MAX_PHOTO_SIDE = 3000           # longer side after shrinking; larger photos are shrunk, smaller ones kept.
#                                 High on purpose: thin branches need pixels (a phone original keeps 2× the
#                                 detail of 1500 px). The AI models shrink internally anyway; only the colour
#                                 clean-up and measuring work at this size.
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
MAIN_LIMB_MIN_THICKNESS = 0.40  # tuned · from the trunk or leader and thicker than 40 % of the trunk = main limb …
MAIN_LIMB_MIN_LENGTH = 0.20     # tuned · … or longer than 20 % of tree height (young trees have slim main limbs)
TWIG_MAX_LENGTH = 0.05          # tuned · shorter than 5 % of tree height = twig, ignored
MAX_TILT_CORRECTION_DEG = 5     # tuned · trunk tilt up to this = phone tilt → corrected; more = tree leans → not corrected, angles less certain

# Shoot groups (chunks of thin growth, kept or cut as a whole at their base; rules.py)
SHOOT_GROUP_UP_DEG = 25         # tuned · group pointing within 25° of straight up = upright thicket → 🔴 (water sprouts)
SHOOT_GROUP_DOWN_DEG = 110      # tuned · group pointing more than 110° from up = hanging → 🔴
#                                 a group is upright / hanging only if MOST of its shoots are; growing inward → 🟡

# ── Measuring (measure.py) ────────────────────────────────────────────────────
LEADER_MAX_DEG = 30             # tuned · the trunk continues / a leader is within 30° of straight up
FORK_SHARE = 0.35               # tuned · an arm with ≥ 35 % of the strongest arm's wood is a real fork (ends the trunk)
TURN_PENALTY_DEG = 140          # tuned · a branch prefers to go straight: an arm turning this far counts least …
TURN_MIN_WEIGHT = 0.15          # tuned · … but never less than 15 % of its wood
CROTCH_SHARE = 0.10             # tuned · a strong arm leaving a limb within 10 % of tree height is a limb too
MIN_BRANCH_LENGTH = 0.08        # tuned · shorter than 8 % of tree height: not a branch of its own, only twigs / chunks
MAX_SIDE_BRANCHES = 30          # tuned · at most this many side branches are judged, the largest first
ANGLE_SAMPLE_SHARE = 0.05       # tuned · a branch's direction is taken over its first 5 % of tree height
CROSSING_STRAIGHT_DEG = 30      # tuned · 4 arms with two pairs this close to straight = two branches crossing
CHILD_THICKER_RATIO = 1.3       # tuned · a "child" 1.3 × thicker than its parent is probably the wrong parent
LOW_CONFIDENCE = 0.6            # tuned · branches through a crossing or closing a loop → 🟡 check at the tree
LEANING_CONFIDENCE = 0.8        # tuned · trunk leans more than MAX_TILT_CORRECTION_DEG: angles less certain
# Extreme crown: too many branches to judge one by one → only trunk, leader and main limbs are assessed
MAX_HOLE_SHARE = 0.0001         # tuned · holes up to 0.01 % of the photo are filled (rough bark), larger are real gaps
MAX_FORK_SHARE = 0.015          # tuned · two forks closer than this (share of the photo's longer side) can be one
# A chunk = a spot where many short shoots sprout (measure.py). Every other branch gets its own line.
CHUNK_SHORT_SHOOT = 0.10        # tuned · a shoot shorter than 10 % of tree height, with nothing growing from it
CHUNK_MIN_SHOOTS = 4            # tuned · at least 4 such shoots within CROWDED_DISTANCE on one branch = a chunk
MAX_CHUNKS_PER_BRANCH = 2       # agreed · at most this many cut points on one branch

# ── Thick branches carry on (rules.py, thin_growth.py) ───────────────────────
CONTINUE_END_SHARE = 0.30       # a side branch leaving its thick branch in the last 30 % …
CONTINUE_MAX_DEG = 30           # … within 30° of its direction is the branch carrying on → never cut
PAINT_UNMARKED_RED = True       # team decision: crown wood with no branch of its own is painted red
EXTEND_LOOK_BACK = 0.08         # tuned · a tip's direction is taken over its last 8 % of tree height
EXTEND_STEP = 0.015             # tuned · followed on in steps of 1.5 % of tree height …
EXTEND_MAX_GAP = 0.04           # tuned · … across gaps in the mask up to 4 %
EXTEND_CONE_DEG = 30            # tuned · only within 30° of the tip's direction
COVER_WIDTH = 1.3               # tuned · a branch owns the wood within 1.3 × its half-width
MIN_RED_PIECE = 0.00004         # tuned · red specks smaller than this share of the photo are ignored

# ── Competing with the leader, and forked tips ───────────────────────────────
LEADER_TREES = ("apple", "pear", "quince")   # trained with a central leader; stone fruit often has an open centre
COMPETITOR_MAX_DEG = 30         # agreed · a thin branch off the trunk / leader this upright competes with the leader
#                                 (nebraska_p5_narrow_crotch, pnw_p8_competing_leaders)
FORKED_TIP_RATIO = 0.95         # tuned · a shoot at least this long compared with the rest of its limb beyond the
#                                 fork is one arm of a forked tip, not a water sprout → never 🔴

# ── Green unless there is a solid reason: when a doubt is real enough to ask the user ──
# A narrow fork must also be narrow when measured further from the joint (the traced line bends there):
# (skip, length along the branch, length along the parent), shares of tree height
FORK_CHECKS = ((0.06, 0.10, 0.05), (0.06, 0.20, 0.20))   # tuned on 18 forks judged by eye
BUNCH_SHARE = 2 / 3             # tuned · a bunch is upright / hanging / inward only if this share of its shoots is,
#                                 and at least CHUNK_MIN_SHOOTS of them
SHOOT_STRAIGHT = 0.85           # tuned · tip-to-base distance ÷ line length; wigglier lines are traced mesh, not shoots

# ── Not too much in one year ──────────────────────────────────────────────────
MAX_REMOVAL_SHARE = 1 / 3       # nebraska_p8_removal_limit_2
MAX_LARGE_CUTS = 3              # nebraska_p8_narrow_crotch
MAX_RED_PER_TREE = 5            # agreed safeguard · at most this many 🔴 at once, the most certain; rest next year
SPROUT_NOT_AT_END_SHARE = 0.15  # agreed safeguard · starting in the last 15 % of its limb = the limb's tip, not a sprout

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
SEGMENTATION_MODEL = "nvidia/segformer-b2-finetuned-ade-512-512"   # tree shapes + trunk pixels (tree_locator.py)
VLM_MODEL = "qwen2.5vl:3b"      # photo verdict + which tree is ours, via Ollama (tree_locator.py)
VLM_URL = "http://localhost:11434/api/generate"
VLM_TIMEOUT_S = 90              # no answer in time → go on without the verdict (UNCHECKED_CONFIDENCE)
VLM_IMAGE_PIXELS = 1_000_000    # photo sent to Qwen at about this size, both sides multiples of 28:
#                                 then Qwen's coordinates match the image exactly
SAM_MODEL = "facebook/sam2.1-hiera-small"   # outline of our tree (tree_outline.py)

# ── Locate the tree (tree_locator.py) ─────────────────────────────────────────
TREE_CLASSES = ("tree", "palm")  # SegFormer (ADE20K) classes that count as tree; everything else is not
CLOSE_GAPS_SHARE = 0.004        # tuned · join tree pieces up to 0.4 % of the photo's longer side apart
MIN_TREE_PART_SHARE = 0.01      # tuned · a tree shape must cover ≥ 1 % of the photo
TRUNK_POINTS = 3                # points on the trunk given to SAM 2 (more points → whole tree, not a part)
TRUNK_POINTS_SPAN = 0.15        # tuned · the points are spread over the lowest 15 % of the tree's height
TRUNK_BASE_MIN_Y = 0.5          # the trunk base must be in the lower half of the photo, else "no trunk base"

# ── Outline the tree (tree_outline.py) ────────────────────────────────────────
# SAM 2 gives the AREA of our tree (branches + sky gaps between them). The colour clean-up then
# removes pixels with the gap (sky) colour, not the bark colour, and keeps what is connected to the trunk.
TRUNK_SAMPLE_SHARE = 0.005       # tuned · bark colour from discs this big (share of longer side) on the trunk points
GAP_SKIP_BOTTOM = 0.20          # tuned · learn the gap colour above the lowest 20 % of the tree (not the ground)
GAP_RING_SHARE = 0.02           # tuned · from a ring this wide (share of the longer side) around the area
GAP_MAX_DISTANCE = 2.0          # tuned · a pixel is gap if this close to a gap colour (in that colour's spreads);
#                                 larger removes more (also thin twigs), smaller keeps more sky
COLOUR_MARGIN = 1.0             # tuned · …and it must be this much closer to the gap colour than to the bark
MIN_BRANCH_THICKNESS = 0.18     # agreed · thinner than 18 % of the trunk = thin growth → shoot groups, not branches
MIN_BRANCH_RADIUS_PX = 2        # the disc used for this is never smaller than 2 px: with 1 px the setting has
#                                 no effect on small photos (a pixel limit, only so small and large photos behave alike)
MIN_SHOOT_GROUP_SHARE = 0.0005  # tuned · shoot groups smaller than 0.05 % of the tree's area are ignored
#                                 (measure.py merges groups on the same branch closer than CROWDED_DISTANCE)
MAX_BRIDGE_SHARE = 0.05         # tuned · loose structure pieces are reconnected if a path through the mask to the
#                                 tree is shorter than 5 % of the tree's height
MAX_CHUNK_SHARE = 0.10          # agreed · a chunk holding more than 10 % of the tree is split where it joins the
#                                 branches; if it can't be split it may only be 🟡, never cut as a whole
MIN_TREE_IN_AREA = 0.10         # tuned · less than 10 % of the area left → branches look like the sky
#                                 (e.g. snow on the branches) → clean-up skipped, retake

# Local contrast: removes the hazy gaps between twigs (each pixel compared with its surroundings)
CONTRAST_WINDOW = 0.012         # tuned · size of "right next to it": 1.2 % of the photo's longer side
CONTRAST_SHARE = 0.35           # tuned · a branch pixel is ≥ 35 % of the way from the local sky to the bark
CONTRAST_BARK_MARGIN = 12       # tuned · or this close to the bark's brightness (0–255)
CONTRAST_MIN_GAP = 40           # tuned · applied only where the surroundings are this much brighter than bark

# SAM check: an outline that reaches much less high or wide than SegFormer's rough shape is asked again
USE_SAM_CHECK = False           # off: SegFormer's shape sometimes includes a road or the trees behind, and the
#                                 check then replaced SAM's correct outline with that wrong shape
SAM_MIN_REACH = 0.7             # tuned · must reach 70 % of the rough shape's height and width
SAM_MIN_INSIDE = 0.8            # tuned · a second outline must lie ≥ 80 % in or near the rough shape (no leaks)
SAM_SHAPE_MARGIN = 0.03         # tuned · "near the shape" = within 3 % of the photo's longer side
TRUNK_GROUND_OFFSET = 0.12      # tuned · "not this" points this far left / right of the trunk base (share of height)
# Ground stuck to the trunk: flat patches beside the lower trunk are removed
TRUNK_ZONE = 0.40               # tuned · looked for in the lowest 40 % of the tree
TRUNK_CORRIDOR = 1.8            # tuned · column kept around the trunk: 1.8 × the trunk's width
LIMB_RISE = 0.10                # tuned · a piece beside the trunk rising less than 10 % of the tree is ground

# ── Ask about this branch (ask.py): search the guides, answer with a local model ──
OLLAMA_URL = "http://localhost:11434"
LLM_MODEL = "qwen2.5:3b"        # writes the answer
EMBED_MODEL = "nomic-embed-text"   # turns passages and questions into vectors for the search
LLM_TIMEOUT_S = 90              # the first answer after a photo includes loading the model
ASK_PASSAGES = 3                # passages found by the question, besides the branch's own rule passages

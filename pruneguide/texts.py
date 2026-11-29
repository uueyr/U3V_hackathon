"""Every fixed text the user sees (no AI). Same words in the app, hover, walk-through and PDF.

Edit wording here only. {placeholders} are filled in by the code.
"""

COLOUR_LABEL = {"red": "Cut", "yellow": "Be careful", "green": "Keep"}
COLOUR_ICON = {"red": "🔴", "yellow": "🟡", "green": "🟢"}

# Yellow reasons: icon, short label, and the check-at-the-tree → action (never "ask an expert")
YELLOW = {
    "unclear_in_photo": {
        "icon": "👁",
        "label": "Not sure from the photo",
        "why": "We can't see this branch clearly in the photo.",
        "check": "Find this branch on the tree. Does it grow straight up from a limb?",
        "if_yes": "Cut it off where it starts.",
        "if_no": "Keep it.",
        "topic": "water_sprouts",
    },
    "borderline": {
        "icon": "≈",
        "label": "Borderline",
        "why": "It almost meets the rule: {detail}.",
        "check": None,                 # the proposed action comes from rules.py (surroundings)
        "if_yes": None,
        "if_no": None,
        "topic": None,
    },
    "depth_unknown": {
        "icon": "?",
        "label": "Photo can't show depth",
        "why": "{detail}, but a photo can't show whether that is really so.",
        "check": "Look at the tree: {check}",
        "if_yes": "{if_yes}",
        "if_no": "{if_no}",
        "topic": None,
    },
    "narrow_fork": {
        "icon": "⑂",
        "label": "Narrow fork",
        "why": "The fork where this branch starts is narrow and can split under a heavy crop.",
        "check": "Look into the fork. Is bark wedged in the fork, or is there a crack?",
        "if_yes": "Cut the thinner of the two limbs (see how to cut a big branch).",
        "if_no": "Keep it: the wood has grown together and is strong.",
        "topic": "narrow_crotch",
    },
    "too_much_this_year": {
        "icon": "⏳",
        "label": "Cut next year",
        "why": "It would normally be cut, but cutting it too would remove more than one-third of the tree this year.",
        "check": None,
        "if_yes": None,
        "if_no": None,
        "action": "Leave it this year and cut it next year.",
        "topic": "removal_limit",
    },
    "big_cut": {
        "icon": "⚠",
        "label": "Big cut",
        "why": "This is a large branch; removing it changes the whole tree.",
        "check": "Cut it only if one of these is true: it rubs another main limb · it has dark, sunken or gummy dead patches · the tree has more than four or five main limbs and this one crowds the others · it grows into the centre.",
        "if_yes": "Cut it with the big-branch method below.",
        "if_no": "Keep it this year.",
        "topic": "tree_shape",
    },
}

DEPTH_CHECKS = {
    "crossing": {
        "detail": "It seems to cross branch {other}",
        "check": "do the two branches touch or rub (worn bark)?",
        "if_yes": "Cut this one, the thinner branch, at its base.",
        "if_no": "Keep both.",
    },
    "inward": {
        "detail": "It seems to grow into the centre of the tree",
        "check": "standing under the tree, does it grow toward the middle?",
        "if_yes": "Cut it where it starts.",
        "if_no": "Keep it.",
    },
    "inward_group": {
        "detail": "This group of thin shoots seems to grow into the centre of the tree",
        "check": "standing under the tree, do these shoots point toward the middle?",
        "if_yes": "Cut the whole group off where it grows from the branch (at the ✂ mark).",
        "if_no": "Keep it: it carries fruit buds.",
    },
    "crowded_group": {
        "detail": "This group of thin shoots seems to sit in a crowded part of the crown",
        "check": "is it inside the crown, touching other shoots or shaded by branches right above it?",
        "if_yes": "Cut the whole group off where it grows from the branch (at the ✂ mark), so light reaches the centre.",
        "if_no": "Keep it: it has room and light, and carries fruit buds.",
    },
}

HOW_TO_CUT = ("Cut it just outside the raised ring where it starts (at the mark). Leave no stub, "
              "don't cut flush and use no wound paint.")

# "Not sure from the photo": the question depends on what the branch seemed to do
UNCLEAR_CHECKS = {
    "R1_water_sprout": {"check": "Find this branch on the tree. Does it grow straight up from a limb?",
                        "if_yes": "Cut it off where it starts.", "if_no": "Keep it."},
    "R2_hanging": {"check": "Find this branch on the tree. Does it point down and shade or touch the branches below it?",
                   "if_yes": "Cut it back to a side branch that grows upward, or off where it starts.",
                   "if_no": "Keep it."},
    "group_up": {"check": "Find these shoots on the tree. Do they grow straight up from a limb?",
                 "if_yes": "Cut the whole group off where it grows from the branch (at the mark).",
                 "if_no": "Keep them: they carry fruit buds."},
    "group_down": {"check": "Find these shoots on the tree. Do they hang down and shade the branches below?",
                   "if_yes": "Cut the whole group off where it grows from the branch (at the mark).",
                   "if_no": "Keep them: they carry fruit buds."},
}

# "Borderline": the same test the proposed action is based on (room around the branch)
BORDERLINE_CHECKS = {
    "R1_water_sprout": {"check": "Look at the room around it. Is it touching or crowding other branches?",
                        "if_yes": "Cut it off where it starts.",
                        "if_no": "Keep it: it can fill the gap as new fruiting wood."},
    "R2_hanging": {"check": "Does it droop onto or shade the branches below it?",
                   "if_yes": "Cut it back to a side branch that grows upward, or off where it starts.",
                   "if_no": "Keep it."},
}

# "Cut next year": nothing to do now, one check next season
NEXT_YEAR_CHECK = {"check": "Next pruning season: is it still there and growing the same way?",
                   "if_yes": "Cut it then, where it starts.", "if_no": "Keep it."}

# Guide passages (ids in data/knowledge.csv) that support each rule or chunk check: chosen by hand,
# because "any passage with the same topic" also finds headings like "See page 2."
RULE_SOURCES = {
    "R1_water_sprout": ["nebraska_p8_water_sprouts", "utah_p6_water_sprouts"],
    "R2_hanging": ["ohio_p20_downward_branches", "utah_p6_downward_branches"],
    "R3_crossing": ["nebraska_p7_crossing_branches", "utah_p6_crossing_branches"],
    "R4_inward": ["nebraska_p8_inward_growth", "pnw_p17_inward_growth"],
    "R5_narrow_fork": ["ohio_p9_narrow_crotch", "utah_p18_narrow_crotch"],
    "group_up": ["nebraska_p8_water_sprouts", "pnw_p17_water_sprouts"],
    "group_down": ["ohio_p20_downward_branches", "utah_p13_water_sprouts"],
    "inward_group": ["utah_p6_inward_growth", "pnw_p10_general_principles"],
    "crowded_group": ["pnw_p10_general_principles", "utah_p14_general_principles"],
}
CUT_SOURCES = ["pnw_p4_cut_technique"]
NEXT_YEAR_SOURCES = ["nebraska_p8_removal_limit_2", "nebraska_p8_narrow_crotch"]

BIG_BRANCH_METHOD = [
    "First cut partway through from underneath, a little away from the trunk, so the bark doesn't tear.",
    "Then cut from above, slightly further out, so the branch falls.",
    "Remove the short stub with a final cut just outside the branch collar (the raised ring at its base). Leave no stub and don't cut flush with the trunk.",
    "No wound paint.",
]
BIG_BRANCH_SOURCES = ["pnw_p5_cut_technique", "ohio_p7_cut_technique", "pnw_p3_cut_technique", "nebraska_p5_cut_technique_2"]

DEAD_WOOD_TIP = (
    "Also check for dead, broken or diseased branches and remove them every year. "
    "Look for dark, blackened and sunken patches on the bark; blackened shoots that still hold dead leaves in winter; "
    "and gummy, dead areas, mostly on cherries. If such an area goes around most of a branch, cut off the whole branch."
)
DEAD_WOOD_SOURCES = ["nebraska_p7_dead_damaged_wood", "utah_p9_dead_damaged_wood", "pnw_p15_dead_damaged_wood"]

PHOTO_TIPS = [
    "Take the photo when the tree has no leaves.",
    "Get the whole tree in the photo, with a little space around it.",
    "Stand 5–10 m away and hold the phone level, not pointing up.",
    "Make sure the sky is behind the crown, not another tree or a house.",
    "Upload the original photo from your phone, not one sent through a messenger: those are made smaller, and thin branches get lost.",
]

# Photo decision tree messages
TOO_LEAFY = ("🍃 This tree still has leaves, so its branches can't be seen. "
             "Take the photo after the leaves have fallen. Best time to prune {tree}: {months}.")
IN_BLOOM = ("🌸 This tree is in bloom, so the flowers hide its branches. "
            "Take the photo when it is bare. Best time to prune {tree}: {months}.")
PARTLY_LEAFY = "🍃 Some leaves hide branches, so some results are less certain."
LEAVES_UNCHECKED = "We couldn't check the photo for leaves, so some results are less certain."
NO_TREE = ("🌳 We couldn't find a fruit tree in this photo. Take a photo of one tree, "
           "with the whole tree and the bottom of its trunk in the picture.")
TOO_CLUTTERED = ("Another tree or a busy background is behind this tree. "
                 "Step to the side so the crown is against the sky, and take the photo again.")
SOME_CLUTTER = "Busy background: some results are less certain."
RETAKE = "Please take the photo again: {issues}."

QUALITY_ISSUES = {
    "no_trunk": "we couldn't find a clear trunk",
    "too_few_branches": "we found too few branches",
    "tree_too_small": "the tree is too small in the photo",
    "tree_too_big": "the tree fills almost the whole photo",
    "no_trunk_base": "step back so the bottom of the trunk is in the photo",
    "branches_like_background": ("the branches look the same colour as the sky behind them "
                                 "(snow on the branches?); take the photo when the branches are clear"),
}

# Photo problems that never stop the plan: shown as a warning next to it (photo_check.py)
WARNING_ISSUES = {
    "touches_edge": ("⚠️ The tree touches the edge of the photo, so we treat it as ending there. "
                     "Consider retaking the photo with the whole tree in it."),
    "dense_crown": ("🌿 This crown is very dense, so we only assessed the trunk and main limbs. "
                    "Thin it gradually, at most one third per year."),
}

# Prompt for Qwen2.5-VL (tree_locator.py). {width} and {height} are filled in with the image size.
# The answer is read by code: keep the JSON keys and labels exactly as they are.
VLM_PROMPT = """You help a fruit-tree pruning app. The photo is {width}×{height} pixels.
Find the MAIN TREE: the fruit tree closest to the camera whose trunk reaches the ground.
Answer with JSON only:
{{
  "tree_found": true or false,
  "trunk_point": [x, y],
  "foliage": "bare" or "partly_leafy" or "leafy" or "in_bloom"
}}
trunk_point: roughly where the main trunk meets the ground, in pixels of this image (x from the left, y from the top).
foliage:
- bare: no leaves, branches clearly visible
- partly_leafy: some leaves, but most branches still visible
- leafy: leaves hide most of the branches
- in_bloom: flowers hide most of the branches (a few buds or single flowers = bare)
If there is no fruit tree in the photo, answer {{"tree_found": false}}."""

# Season
WRONG_SEASON = "⚠️ Don't cut now! Best time to prune {tree}: {windows}. Dead, broken or diseased wood and water sprouts can be removed any time."
RIGHT_SEASON = "✅ Good time to prune {tree}."
WRONG_SEASON_SOURCE = "nebraska_p2_water_sprouts"

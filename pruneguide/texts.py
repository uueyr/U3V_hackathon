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
        "why": "This is a main limb; removing it changes the whole tree.",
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
}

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
]

# Photo decision tree messages
TOO_LEAFY = ("🍃 This tree still has leaves, so its branches can't be seen. "
             "Take the photo after the leaves have fallen. Best time to prune {tree}: {months}.")
PARTLY_LEAFY = "🍃 Some leaves hide branches, so some results are less certain."
TOO_CLUTTERED = ("Another tree or a busy background is behind this tree. "
                 "Step to the side so the crown is against the sky, and take the photo again.")
SOME_CLUTTER = "Busy background: some results are less certain."
RETAKE = "Please take the photo again: {issues}."

QUALITY_ISSUES = {
    "no_trunk": "we couldn't find a clear trunk",
    "too_few_branches": "we found too few branches",
    "tree_too_small": "the tree is too small in the photo",
    "tree_too_big": "the tree fills almost the whole photo",
    "touches_edge": "the tree is cut off at the edge of the photo",
}

# Season
WRONG_SEASON = "⚠️ Don't cut now! Best time to prune {tree}: {windows}. Dead, broken or diseased wood and water sprouts can be removed any time."
RIGHT_SEASON = "✅ Good time to prune {tree}."
WRONG_SEASON_SOURCE = "nebraska_p2_water_sprouts"

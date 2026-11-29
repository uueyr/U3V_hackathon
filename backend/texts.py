"""Every fixed text the user sees (no AI). Same words in the app, hover, walk-through and PDF.

Edit wording here only. {placeholders} are filled in by the code.
"""

COLOUR_LABEL = {"red": "Cut", "yellow": "Be careful", "green": "Keep"}
COLOUR_ICON = {"red": "🔴", "yellow": "🟡", "green": "🟢"}

# Yellow reasons: icon, short label, and the check-at-the-tree → action (never "ask an expert").
# Written for someone who has never pruned: no angles, no "limb", "crotch" or "scaffold".
YELLOW = {
    "unclear_in_photo": {
        "icon": "👁",
        "label": "Not sure from the photo",
        "why": "We can't see this clearly in the photo, so check it yourself.",
        "check": None,                 # per case: UNCLEAR_CHECKS
        "if_yes": None,
        "if_no": None,
        "topic": "water_sprouts",
    },
    "borderline": {
        "icon": "≈",
        "label": "Borderline",
        "why": "It only just fits the rule.",
        "check": None,                 # per case: BORDERLINE_CHECKS
        "if_yes": None,
        "if_no": None,
        "topic": None,
    },
    "depth_unknown": {
        "icon": "?",
        "label": "Photo can't show depth",
        "why": "A photo can't show what is in front and what is behind.",
        "check": None,                 # per case: DEPTH_CHECKS
        "if_yes": None,
        "if_no": None,
        "topic": None,
    },
    "narrow_fork": {
        "icon": "⑂",
        "label": "Tight V",
        "why": "This branch may leave in a tight V, which can split when it is heavy with fruit.",
        "check": "Look where this branch starts. Is it a tight V with a crack, or a deep crease where the bark folds inward?",
        "if_yes": "Cut off the thinner of the two branches (if it is thick, use the three cuts below).",
        "if_no": "Keep it. If it is a tight V and the branch still bends easily, wedge a short stick in to open it wider.",
        "topic": "narrow_crotch",
    },
    "too_much_this_year": {
        "icon": "⏳",
        "label": "Cut next year",
        "why": "Cutting this too would remove more than one third of the tree this year.",
        "check": None,
        "if_yes": None,
        "if_no": None,
        "action": "Leave it this year and cut it next year.",
        "topic": "removal_limit",
    },
    "too_tall": {
        "icon": "↧",
        "label": "Too high",
        "why": "It reaches above the height you chose.",
        "check": "Is there a side branch below your height line that it can be cut back to?",
        "if_yes": "Cut it back to just above that side branch, leaving no long stub.",
        "if_no": "Keep it this year and look again next year.",
        "how": "Lower a tall tree over 2 to 3 years, not all at once.",
        "topic": "tree_shape",
    },
    "big_cut": {
        "icon": "⚠",
        "label": "Big branch",
        "why": "This is a big branch, so check before cutting it.",
        "check": None,                 # per case: BIG_CHECKS
        "if_yes": None,
        "if_no": None,
        "topic": "tree_shape",
    },
}

# One sentence saying what we saw, by rule or by kind of shoot bunch
SEEN = {
    "R1_water_sprout": "This shoot grows straight up from a bigger branch.",
    "R2_hanging": "This branch hangs down.",
    "R3_crossing": "This branch seems to cross another one.",
    "R4_inward": "This branch seems to grow into the middle of the tree.",
    "R5_narrow_fork": "",
    "R6_competitor": "This upright branch competes with the main stem at the top of the tree.",
    "forked_tip": "",
    "R8_too_tall": "",
    "group_up": "Most shoots in this bunch grow straight up.",
    "group_down": "Most shoots in this bunch hang down.",
    "inward_group": "This bunch of thin shoots seems to grow into the middle of the tree.",
}

# Why it matters, one sentence per rule (from the guides listed in RULE_SOURCES)
WHY = {
    "R1_water_sprout": "Shoots like this give little fruit and shade the middle of the tree.",
    "R2_hanging": "Branches like this shade the ones below.",
    "R3_crossing": "Branches that rub can damage each other.",
    "R4_inward": "It blocks light from the middle of the tree.",
    "R6_competitor": "It competes with the main stem and crowds the top of the tree.",
}
WHY["group_up"], WHY["group_down"], WHY["inward_group"] = WHY["R1_water_sprout"], WHY["R2_hanging"], WHY["R4_inward"]

# The rule every answer points to (added by code, never by the language model)
RULE_NAMES = {
    "R1_water_sprout": "Rule 1 · Shoot growing straight up",
    "R2_hanging": "Rule 2 · Hanging branch",
    "R3_crossing": "Rule 3 · Crossing branches",
    "R4_inward": "Rule 4 · Growing toward the middle",
    "R5_narrow_fork": "Rule 5 · Tight V",
    "R6_competitor": "Rule 6 · Competing with the main stem",
    "R8_too_tall": "Rule 8 · Above your height limit",
    "SG_chunk": "Rule 7 · Bunch of thin shoots",
    "NONE": "No rule applies: keep it",
}

# Shown with the red paint (thin_growth.py): a team rule, so the guides' limits are said next to it
THIN_RED_NOTE = ("Red paint: thin growth that doesn't carry a main branch on. Cut it, but keep short stubby shoots "
                 "(they carry fruit) and never remove more than one third of the tree in a year.")

# The user turned a yellow branch red after checking it at the tree
MARKED_LABEL = "Cut (your choice)"
KEPT_LABEL = "Keep (your choice)"
TOO_MUCH_MARKED = ("⚠️ The cuts marked now remove more than one third of the tree's branches. "
                   "Leave some for next year.")

# Shown under an example photo on the web page, by file name
EXAMPLE_NOTES = {"picture2.jpg": "AI-generated picture"}

# Wood with no colour on the plan was not checked: shown in the colour key only
NOT_CHECKED_LABEL = "Not checked"

# Facts every answer gets, whatever the search finds (nebraska_p8_removal_limit_2, nebraska_p8_narrow_crotch,
# nebraska_p2_water_sprouts): the model must not guess limits or seasons
ASK_FACTS = ["In one year never remove more than one third of the tree, and at most 3 large branches.",
             "Straight-up shoots and dead or diseased wood can be removed at any time of year."]

# "Ask about this branch" (ask.py)
ASK_LABEL = "AI answer, can be wrong. The plan comes from the rules."
ASK_NOT_COVERED = "Our guides don't cover this. Follow the check shown for this branch."
ASK_OFFLINE = "The AI answer isn't available right now. Here are the guide passages."
# "When can I cut?" is answered by code from the pruning calendar, never by the model
ASK_WHEN_WORDS = (r"\b(season|summer|winter|spring|autumn|january|february|march|april|june|july|august|september|"
                  r"october|november|december|month|months|time of (the )?year|in (the )?fall|"
                  r"when (can|should|do|to|is|would)|(cut|prune|do (it|this)) (right )?(now|today))\b")
ASK_WHEN_LABEL = "From the pruning calendar, not written by AI."
ASK_WHEN_KEEP = "Keep this branch, so there is no cutting date for it."
ASK_WHEN_ANY_TIME = "This is a straight-up shoot: you can cut it at any time of year."
ASK_WHEN_MONTHS = "Best time to prune {tree}: {months}. {today} Dead, broken or diseased wood can be removed any time."
ASK_WHEN_UNKNOWN = "Follow the pruning months shown with your plan. Dead, broken or diseased wood can be removed any time."
ASK_WHEN_NO_TREE = ("You didn't choose a tree type, so we can't say which months are best. "
                    "Dead, broken or diseased wood can be removed any time.")
ASK_WHEN_GOOD, ASK_WHEN_BAD = "Today is in that time.", "Today is not in that time, so wait."
ASK_WHEN_CHECK_FIRST = "Do the check first: cut only if it says so."
ASK_WHEN_SOURCE = "nebraska_p2_water_sprouts"

ASK_SYSTEM = """You answer a beginner's question about ONE branch of their fruit tree.
Rules:
- The decision for this branch is fixed. Never change it, never soften it, never decide differently.
- Use only the facts below and the guide passages. Add nothing from your own knowledge.
- If they don't answer the question, reply exactly: """ + ASK_NOT_COVERED + """
- At most 3 short sentences, everyday words.
- Never send the user to someone else for advice."""

DEPTH_CHECKS = {
    "crossing": {
        "check": "Does it touch or rub the other branch? Look for scraped bark.",
        "if_yes": "Cut off this one, the thinner of the two, where it starts.",
        "if_no": "Keep both.",
    },
    "inward": {
        "check": "Stand under the tree. Does it point toward the middle?",
        "if_yes": "Cut it off where it starts.",
        "if_no": "Keep it.",
    },
    "inward_group": {
        "check": "Stand under the tree. Do these thin shoots point toward the middle?",
        "if_yes": "Cut off the whole bunch where it starts (at the number on the photo).",
        "if_no": "Keep them: fruit grows here.",
    },
}

HOW_TO_CUT = ("Cut it just outside the raised ring where it starts (at the mark). Leave no stub, "
              "don't cut flush and use no wound paint.")

# "Not sure from the photo": the question depends on what the branch seemed to do
UNCLEAR_CHECKS = {
    "R1_water_sprout": {"check": "Does it grow straight up from a bigger branch?",
                        "if_yes": "Cut it off where it starts.", "if_no": "Keep it."},
    "R2_hanging": {"check": "Does it rest on or shade the branches below it?",
                   "if_yes": "Cut it back to a part that points up. If there is none, cut it off where it starts.",
                   "if_no": "Keep it."},
    "forked_tip": {"check": "Is this one of two similar branches where a bigger branch splits at its end?",
                   "if_yes": "Keep it: it is the tip of that branch.",
                   "if_no": "It is a shoot growing straight up: cut it off where it starts."},
    "group_up": {"check": "Do these thin shoots grow straight up?",
                 "if_yes": "Cut off the whole bunch where it starts (at the number on the photo).",
                 "if_no": "Keep them: fruit grows here."},
    "group_down": {"check": "Do these thin shoots hang down and shade the branches below?",
                   "if_yes": "Cut off the whole bunch where it starts (at the number on the photo).",
                   "if_no": "Keep them: fruit grows here."},
}

# "Borderline": the same test the proposed action is based on (room around the branch)
BORDERLINE_CHECKS = {
    "R1_water_sprout": {"check": "Is it touching or squeezed against other branches?",
                        "if_yes": "Cut it off where it starts.",
                        "if_no": "Keep it: it has room to become a fruit branch."},
    "R2_hanging": {"check": "Does it rest on or shade the branches below it?",
                   "if_yes": "Cut it back to a part that points up. If there is none, cut it off where it starts.",
                   "if_no": "Keep it."},
}

# Big branches: one question about the reason it was marked
BIG_CHECKS = {
    "R1_water_sprout": {"check": "Does it grow straight up and shade the middle of the tree?",
                        "if_yes": "Cut it off where it starts, using the three cuts below.",
                        "if_no": "Keep it this year."},
    "R2_hanging": {"check": "Does it hang so low that it shades the branches under it?",
                   "if_yes": "Shorten it: cut back to a side branch that points up.",
                   "if_no": "Keep it."},
}
BIG_SOURCES = {"R1_water_sprout": ["opencenter_p3_water_sprouts"], "R2_hanging": []}

# "Cut next year": nothing to do now, one check next season
NEXT_YEAR_CHECK = {"check": "Next winter: is it still there and growing the same way?",
                   "if_yes": "Cut it off then, where it starts.", "if_no": "Keep it."}

# Guide passages (ids in data/knowledge.csv) that support each rule or bunch check: chosen by hand,
# because "any passage with the same topic" also finds headings like "See page 2."
RULE_SOURCES = {
    "R1_water_sprout": ["nebraska_p8_water_sprouts", "utah_p6_water_sprouts"],
    "R2_hanging": ["ohio_p20_downward_branches", "utah_p6_downward_branches"],
    "R3_crossing": ["nebraska_p7_crossing_branches", "utah_p6_crossing_branches"],
    "R4_inward": ["nebraska_p8_inward_growth", "pnw_p17_inward_growth"],
    "R5_narrow_fork": ["ohio_p9_narrow_crotch", "utah_p18_narrow_crotch", "nebraska_p6_narrow_crotch"],
    "R6_competitor": ["nebraska_p5_narrow_crotch", "pnw_p8_competing_leaders"],
    "R8_too_tall": ["pnw_p4_tree_shape", "ohio_p20_removal_limit", "nebraska_p7_tree_shape_2"],
    "forked_tip": ["nebraska_p8_water_sprouts"],
    "group_up": ["nebraska_p8_water_sprouts", "pnw_p17_water_sprouts"],
    "group_down": ["ohio_p20_downward_branches", "utah_p13_water_sprouts"],
    "inward_group": ["utah_p6_inward_growth", "pnw_p10_general_principles"],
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
TOO_LEAFY_NO_TREE = ("🍃 This tree still has leaves, so its branches can't be seen. "
                     "Take the photo after the leaves have fallen.")
IN_BLOOM_NO_TREE = "🌸 This tree is in bloom, so the flowers hide its branches. Take the photo when it is bare."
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
    "dense_crown": ("🌿 This crown is very dense, so we only assessed the main limbs and the largest "
                    "side branches. Thin it gradually, at most one third per year."),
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

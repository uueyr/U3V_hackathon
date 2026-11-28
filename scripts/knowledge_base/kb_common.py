"""Shared settings and helpers for the knowledge-base scripts (01–07).

Edit SOURCES to add or remove guides. Edit TOPICS only after the team agrees.
"""
import re
import unicodedata
from pathlib import Path

# ── Paths ────────────────────────────────────────────────────────────────
ROOT = Path(__file__).resolve().parents[2]       # scripts/knowledge_base/ → project root
DATA = ROOT / "data"
WORK = DATA / "_work"            # temporary, gitignored
PDF_DIR = WORK / "pdf"           # 01: downloaded PDFs
PAGES_DIR = WORK / "pages"       # 02: raw text per page
CLEAN_DIR = WORK / "clean"       # 03: cleaned paragraphs per page
CANDIDATES_CSV = WORK / "candidates.csv"   # 04: candidate passages (regenerated)
REVIEWED_CSV = WORK / "reviewed.csv"       # 05: reviewed by agent/human (never overwritten)
KNOWLEDGE_CSV = DATA / "knowledge.csv"     # 06: final
TIMING_CSV = DATA / "fruit_trees_types.csv"           # written in step 05, checked in 07

# ── Sources ──────────────────────────────────────────────────────────────
# kind = "pdf": downloaded automatically. kind = "web": save the page as PDF by hand
# (browser → Print → Save as PDF) to data/_work/pdf/<key>.pdf
SOURCES = {
    "pnw": {
        "source": "PNW Extension — Training and Pruning Your Home Orchard (PNW 400)",
        "url": "https://extension.oregonstate.edu/catalog/pnw-400-training-pruning-your-home-orchard",
        "kind": "pdf",
    },
    "nebraska": {
        "source": "Nebraska Extension — Pruning Fruit Trees (EC1233, 2018)",
        "url": "https://extensionpubs.unl.edu/publication/ec1233/2018/pdf/view/ec1233-2018.pdf",
        "kind": "pdf",
    },
    "utah": {
        "source": "Utah State University Extension — Pruning the Orchard (HG 363, 1994)",
        "url": "https://digitalcommons.usu.edu/psc_facpub/745",
        "kind": "pdf",
    },
    "opencenter": {
        "source": "Penn State Extension — Pruning and Training Home Fruit Trees to an Open Center",
        "url": "https://extension.psu.edu/pruning-and-training-home-fruit-trees-to-an-open-center",
        "kind": "web",
    },
    "ohio": {
        "source": "Ohio State University Extension — Pruning Fruit Trees (Bulletin 313, 1962)",
        "url": "https://core.ac.uk/download/286359994.pdf",
        "kind": "pdf",
    },
}

# ── Controlled vocabularies ──────────────────────────────────────────────
TOPICS = {
    "water_sprouts": "Vigorous upright shoots from the trunk or limbs",
    "suckers": "Shoots from the roots or rootstock",
    "inward_growth": "Branches growing toward the centre of the tree",
    "crossing_branches": "Branches that cross or rub",
    "narrow_crotch": "Narrow angles where branches join, weak attachments",
    "downward_branches": "Hanging or downward-growing branches",
    "competing_leaders": "Two or more tops competing with the main leader",
    "dead_damaged_wood": "Dead, broken or diseased wood",
    "cut_technique": "Where and how to cut: branch collar, stubs, thinning vs heading cuts",
    "removal_limit": "How much can be removed in one season",
    "tree_shape": "Central leader, open centre, modified leader",
    "general_principles": "Why prune, overall approach, light and air in the canopy",
}

# Topics the Rule Engine depends on: verify warns if any has no passage.
RULE_TOPICS = ["water_sprouts", "inward_growth", "crossing_branches",
               "narrow_crotch", "removal_limit", "cut_technique"]

# Keyword hints used by step 04 to suggest topics (suggestions only; a reviewer decides).
TOPIC_KEYWORDS = {
    "water_sprouts": ["water sprout", "watersprout", "upright shoot", "vigorous shoot", "vertical shoot"],
    "suckers": ["sucker", "rootstock", "root sprout"],
    "inward_growth": ["toward the center", "towards the center", "toward the centre", "inward", "interior of the tree"],
    "crossing_branches": ["cross", "rub", "crossing"],
    "narrow_crotch": ["crotch", "narrow angle", "acute angle", "wide angle", "branch angle", "included bark"],
    "downward_branches": ["downward", "hanging", "droop", "pendant"],
    "competing_leaders": ["competing leader", "central leader", "co-dominant", "codominant", "second leader"],
    "dead_damaged_wood": ["dead", "diseased", "damaged", "broken", "dying"],
    "cut_technique": ["collar", "stub", "heading cut", "thinning cut", "flush cut", "pruning cut", "make the cut", "bud"],
    "removal_limit": ["one-third", "one third", "one-fourth", "one fourth", "one-quarter", "percent", "%", "too much"],
    "tree_shape": ["central leader", "open center", "open centre", "modified leader", "vase", "scaffold"],
    "general_principles": ["sunlight", "light penetration", "air circulation", "why prune", "fruit quality"],
}

TIMING_PATTERN = re.compile(
    r"\b(january|february|march|april|may|june|july|august|september|october|november|december|"
    r"winter|spring|summer|autumn|fall|dormant|dormancy|bud ?break|bloom)\b", re.I)

SEASONS = ("winter", "spring", "summer", "autumn")
FRUIT_GROUPS = {
    "pome": ("apple", "pear", "quince"),
    "stone": ("cherry", "plum", "apricot", "peach"),
}

KNOWLEDGE_COLUMNS = ["id", "topic", "source", "url", "page", "text"]
TIMING_COLUMNS = ["species", "fruit_group", "season", "months", "notes", "source", "url", "page"]
CANDIDATE_COLUMNS = ["cand_id", "key", "source", "url", "page", "section", "words",
                     "suggested_topics", "timing_hint", "text", "keep", "topic", "notes"]

# ── Text helpers ─────────────────────────────────────────────────────────
_CHAR_FIXES = {
    "ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl",
    " ": " ", "­": "",  # non-breaking space, soft hyphen
}


def fix_chars(text: str) -> str:
    """Replace PDF ligatures and invisible characters."""
    for bad, good in _CHAR_FIXES.items():
        text = text.replace(bad, good)
    return text


def match_key(text: str) -> str:
    """Reduce text to lowercase letters and digits, for robust 'is this on the page?' checks."""
    text = unicodedata.normalize("NFKC", fix_chars(text)).lower()
    return re.sub(r"[^a-z0-9]", "", text)


def text_on_page(passage: str, page_text: str) -> bool:
    """True if the passage (minus [bracketed] additions) appears on the page, in order."""
    pieces = [match_key(p) for p in re.split(r"\[[^\]]*\]", passage)]
    pieces = [p for p in pieces if len(p) >= 3]
    if not pieces:
        return False
    hay, pos = match_key(page_text), 0
    for piece in pieces:
        i = hay.find(piece, pos)
        if i < 0:
            return False
        pos = i + len(piece)
    return True


def word_count(text: str) -> int:
    return len(text.split())

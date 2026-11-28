"""Data passed between the pipeline steps (the contract every module uses).

Rule: pixel values only where something is drawn (points, outline, cut_point_px).
Every value used for decisions is relative: lengths as a share of tree height,
thickness as a share of trunk thickness, angles in degrees.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, Field

Colour = Literal["green", "yellow", "red"]
Role = Literal["trunk", "leader", "scaffold", "side", "twig"]
Season = Literal["winter", "spring", "summer", "autumn"]
YellowReason = Literal[
    "unclear_in_photo",     # 👁  detection unsure / branch looks foreshortened
    "borderline",           # ≈   measurement inside the rule's borderline band
    "depth_unknown",        # ?   crossing / inward: a photo can't show depth
    "narrow_fork",          # ⑂   fork angle below the limit
    "too_much_this_year",   # ⏳  over the one-third / 3-large-cuts limit → next year
    "big_cut",              # ⚠   main limb matches a rule
]


# ── Step 1 · Season check (timing.py) ────────────────────────────────────────
class PruningWindow(BaseModel):
    season: Season
    months: str                       # shown to the user, e.g. "February–March"
    notes: str
    source: str
    page: int


class SeasonResult(BaseModel):
    tree_type: str
    today: date
    current_season: Season
    right_season: bool
    windows: list[PruningWindow]      # all good pruning windows for this tree type
    warning: str | None = None        # "⚠️ Don't cut now! …" when right_season is False
    summary: str                      # one line for the step log


# ── Steps 2–3 · Photo + tree mask (detect.py) ────────────────────────────────
@dataclass
class TreeMask:
    """Output of the Tree Finder AI. Holds image arrays, so a dataclass, not Pydantic."""
    mask: Any                         # numpy bool array (H×W): True = tree
    image: Any                        # PIL image of the mask, for saving / debugging
    tree_share: float                 # share of the photo covered by the tree
    leaf_score: float                 # 0 = bare, 1 = full of leaves
    method: str                       # "threshold" or the segmentation model name


# ── Steps 4 + 6 · Photo decisions (decisions.py) ─────────────────────────────
class PhotoVerdict(BaseModel):
    label: str                        # e.g. "bare", "partly_leafy", "ok"
    stop: bool = False                # True → no plan, show message
    status: str = "ok"                # too_leafy · too_cluttered · retake · ok
    message: str | None = None        # banner or stop message for the user
    confidence_factor: float = 1.0    # applied to detection confidence (partly leafy / clutter)


# ── Step 5 · TreeParts (measure.py) ──────────────────────────────────────────
class Branch(BaseModel):
    id: int
    role: Role
    parent_id: int | None
    points: list[tuple[int, int]]     # centre line base → tip, pixels: ONLY for drawing
    length: float                     # share of tree height
    thickness: float                  # share of trunk thickness
    angle_from_vertical: float        # degrees at the base: 0 up, 90 horizontal, 180 down
    fork_angle: float | None = None   # degrees between branch and parent at the fork
    confidence: float = 1.0           # how sure detection is about this branch (0–1)
    near_clutter: bool = False        # close to a busy part of the background


class Crown(BaseModel):
    outline: list[tuple[int, int]]    # pixels: ONLY for drawing
    width: float                      # share of tree height
    centre_axis_x: float              # trunk axis, share of image width
    leaf_score: float
    branch_count: int


class TreeParts(BaseModel):
    crown: Crown
    branches: list[Branch]
    tree_height_px: int               # the unit every relative value is based on
    image_size: tuple[int, int]
    clutter_score: float = 0.0        # 0 = clean sky, 1 = hopeless
    quality_issues: list[str] = Field(default_factory=list)


# ── Step 7 · Branch decisions (rules.py) ─────────────────────────────────────
class BranchDecision(BaseModel):
    branch_id: int
    colour: Colour
    rule_id: str                      # e.g. "R02_water_sprout", "NONE" for green
    topic: str | None = None          # knowledge.csv topic for explanations/sources
    cut_certainty: float              # 0–1, shown as % on every branch
    reason_short: str                 # code-made one-liner, e.g. "Water sprout, 4° from vertical"
    yellow_reasons: list[YellowReason] = Field(default_factory=list)
    proposed_action: str | None = None   # borderline cases
    cut_point_px: tuple[int, int] | None = None   # where the ✂ mark is drawn (red / cut answers)
    cut_next_year: bool = False       # moved out by the one-third limit
    user_choice: Literal["cut", "keep"] | None = None   # answer to a 🟡 check


# ── Step 8 · Explanations (explain.py) ───────────────────────────────────────
class Source(BaseModel):
    passage_id: str                   # id in data/knowledge.csv
    source: str
    page: int

    def label(self) -> str:
        return f"{self.source}, p.{self.page}"


class Explanation(BaseModel):
    branch_id: int
    why: str                          # 1 sentence: why this colour
    how: str | None = None            # how to cut (red, or the "yes" answer of a yellow check)
    check: str | None = None          # yellow: what to look at on the tree
    if_yes: str | None = None
    if_no: str | None = None
    detail: str | None = None         # branch facts, e.g. "4° from vertical, grows from ③"
    sources: list[Source] = Field(default_factory=list)


# ── Result Checker (verify.py) ───────────────────────────────────────────────
class ChecklistItem(BaseModel):
    item: str
    status: Literal["pass", "warn", "fail"]
    detail: str
    sources: list[Source] = Field(default_factory=list)


class VerificationReport(BaseModel):
    verdict: Literal["DONE", "PARTIAL", "PROBLEMS"]
    checklist: list[ChecklistItem]
    removed_share: float              # share of the tree removed (length × thickness)
    summary: str

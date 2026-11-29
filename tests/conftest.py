"""Shared test helpers: a real example photo and a hand-made tree (TreeParts).

The sample tree is drawn in pixel coordinates on a 1000×1200 image; tree height = 1000 px,
so a branch of 180 px has length 0.18. Relative values are computed from the points, exactly
the way measure.py does.
"""
from __future__ import annotations

import math
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from backend.models import Branch, Crown, SeasonResult, TreeParts
from backend import timing

IMAGE_SIZE = (1000, 1200)
TREE_HEIGHT_PX = 1000
TRUNK_WIDTH_PX = 40


# ── Test photos ──────────────────────────────────────────────────────────────
EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def example_photo() -> Path:
    """The first example photo (a real-looking bare tree); the test is skipped if there is none."""
    found = sorted(p for p in EXAMPLES.glob("*") if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp", ".heic"))
    if not found:
        pytest.skip("no photo in examples/: the AI steps need a real tree, they don't see drawings as trees")
    return found[0]


@pytest.fixture(scope="session")
def real_photo() -> Image.Image:
    from backend import photo_prep
    return photo_prep.prepare(example_photo())[0]


@pytest.fixture(scope="session")
def real_spot(real_photo):
    """Where the tree is on the real photo, found by SegFormer alone (no Ollama needed)."""
    from backend import tree_locator
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(tree_locator, "_ask_vlm", lambda image: (None, None, 0.0))
        return tree_locator.locate(real_photo)


def make_spot(foliage="bare", tree_found=True, points=((240, 590), (238, 556), (236, 525))):
    """A TreeSpot as tree_locator.py would return it."""
    from backend.models import TreeSpot
    return TreeSpot(tree_found=tree_found, trunk_points=list(points) if tree_found else [], shape=None,
                    foliage=foliage, method="test")


@pytest.fixture
def photo_dir(tmp_path: Path) -> Path:
    return tmp_path


def draw_tree_photo(leafy: bool = False, size: tuple[int, int] = (1000, 1200)) -> Image.Image:
    """A simple bare tree against a blue sky (or with a green leafy crown)."""
    img = Image.new("RGB", size, (125, 175, 235))                       # sky
    d = ImageDraw.Draw(img)
    w, h = size
    base, fork = (w // 2, h - 50), (w // 2, int(h * 0.55))
    d.line([base, fork], fill=(70, 50, 35), width=40)                    # trunk
    for dx, dy in [(-250, -300), (250, -300), (-120, -420), (130, -430)]:
        d.line([fork, (fork[0] + dx, fork[1] + dy)], fill=(70, 50, 35), width=14)
    if leafy:
        d.ellipse([w * 0.15, h * 0.05, w * 0.85, h * 0.6], fill=(60, 140, 50))
    return img


@pytest.fixture
def bare_tree_photo() -> Image.Image:
    return draw_tree_photo()


@pytest.fixture
def leafy_tree_photo() -> Image.Image:
    return draw_tree_photo(leafy=True)


# ── A hand-made TreeParts ────────────────────────────────────────────────────
def _angle_from_vertical(start, end) -> float:
    dx, dy = end[0] - start[0], start[1] - end[1]                       # image y grows downwards
    return math.degrees(math.atan2(abs(dx), dy)) if (dx or dy) else 0.0


def make_branch(id, role, parent, start, end, width_px, parent_dir=None, confidence=1.0) -> Branch:
    length = math.dist(start, end) / TREE_HEIGHT_PX
    angle = _angle_from_vertical(start, end)
    fork = None
    if parent_dir is not None:
        v1 = (end[0] - start[0], end[1] - start[1])
        cos = (v1[0] * parent_dir[0] + v1[1] * parent_dir[1]) / (math.hypot(*v1) * math.hypot(*parent_dir))
        fork = math.degrees(math.acos(max(-1.0, min(1.0, cos))))
    return Branch(id=id, role=role, parent_id=parent, points=[start, end], length=length,
                  thickness=width_px / TRUNK_WIDTH_PX, angle_from_vertical=angle,
                  fork_angle=fork, confidence=confidence)


UP = (0, -1)


def sample_branches() -> list[Branch]:
    """Trunk, leader, 4 main limbs, and one example for every rule:
       5 water sprout · 6 hanging · 7/8 crossing (8 thinner) · 9 narrow fork · 10 plain side branch
       · 11 borderline water sprout (19°)."""
    fork = (500, 650)
    b = [
        make_branch(0, "trunk", None, (500, 1150), fork, 40),
        make_branch(1, "leader", 0, fork, (505, 200), 22, UP),
        make_branch(2, "scaffold", 0, fork, (250, 420), 18, UP),          # left limb
        make_branch(3, "scaffold", 0, fork, (760, 430), 18, UP),          # right limb
        make_branch(4, "scaffold", 0, fork, (300, 600), 17, UP),
        make_branch(9, "scaffold", 0, fork, (620, 360), 17, UP),          # narrow fork (~22° to the trunk)
    ]
    left_dir, right_dir = (-250, -230), (260, -220)
    b += [
        make_branch(5, "side", 2, (380, 530), (388, 380), 5, left_dir),            # water sprout, ~3°
        make_branch(6, "side", 3, (650, 520), (720, 640), 5, right_dir),           # hanging, ~150°
        make_branch(7, "side", 2, (330, 480), (470, 330), 7, left_dir),            # crosses 8
        make_branch(8, "side", 3, (680, 470), (420, 380), 4, right_dir),           # thinner, crosses 7
        make_branch(10, "side", 4, (380, 615), (250, 560), 5, (-200, -50)),        # plain, sideways
        make_branch(11, "side", 3, (700, 480), (752, 330), 5, right_dir),          # borderline, ~19°
    ]
    return b


def make_group(id, parent, base, centre, area_share=0.01) -> Branch:
    """A shoot group (chunk of thin growth): points = [base, centre]."""
    length = math.dist(base, centre) / TREE_HEIGHT_PX
    return Branch(id=id, role="shoot_group", parent_id=parent, points=[base, centre], length=length,
                  thickness=0.05, angle_from_vertical=_angle_from_vertical(base, centre), area_share=area_share,
                  shoots=[[base, centre]] * 4)


def sample_shoot_groups() -> list[Branch]:
    """One example per shoot-group rule (trunk axis at x = 500, crown 200–800):
       20 upright thicket · 21 hanging · 22 inward · 23 crowded centre · 24 outward, outer crown."""
    return [
        make_group(20, 2, (300, 480), (305, 400)),        # straight up
        make_group(21, 3, (740, 450), (760, 520)),        # hanging down
        make_group(22, 2, (280, 450), (360, 420)),        # base outer-left, centre toward the axis
        make_group(23, 1, (505, 420), (470, 380)),        # base in the crown centre
        make_group(24, 3, (760, 440), (820, 410)),        # outward, outer crown
    ]


def make_tree_parts(branches: list[Branch] | None = None, clutter: float = 0.0,
                    issues: list[str] | None = None) -> TreeParts:
    branches = branches if branches is not None else sample_branches()
    crown = Crown(outline=[(200, 200), (800, 200), (800, 700), (200, 700)], width=0.6,
                  centre_axis_x=0.5, foliage="bare", branch_count=len(branches))
    return TreeParts(crown=crown, branches=branches, tree_height_px=TREE_HEIGHT_PX,
                     image_size=IMAGE_SIZE, clutter_score=clutter, quality_issues=issues or [])


@pytest.fixture
def tree_parts() -> TreeParts:
    return make_tree_parts()


# ── Season result for apple in winter ────────────────────────────────────────
@pytest.fixture
def apple_winter() -> SeasonResult:
    from datetime import date
    return timing.check("apple", date(2026, 2, 15))

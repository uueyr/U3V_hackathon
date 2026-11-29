"""PruneGuide main pipeline: one straight sequence, one file per step, no file visited twice.

    python main.py demo/photos/apple1.jpg --tree apple
    python main.py demo/photos/apple1.jpg --tree apple --date 2026-02-15 --pdf

Each step is a single direct call. Errors are not caught here: if a step fails, the traceback
points straight at the file and line. Intermediate results are saved to logs/<timestamp>/.
The Streamlit app (app.py) calls analyse_photo() and check_result() and handles errors itself.

Steps (file):
     1 Season check          timing.py
     2 Prepare photo         photo_prep.py
     3 Locate tree (AI)      tree_locator.py   SegFormer + Qwen2.5-VL: which tree, trunk points, foliage
     4 Leaf check            leaf_check.py     → may stop: no tree / too leafy / in bloom
     5 Outline tree (AI)     tree_outline.py   SAM 2 + colour clean-up: trunk and branches only
     6 Detect branches       measure.py
     7 Clutter + quality     photo_check.py    → may stop: busy background / retake
     8 Colour branches       rules.py
     9 Explanations          explain.py
    10 Draw plan             render.py
    11 Build PDF (optional)  report.py
"""
from __future__ import annotations

import argparse
import json
import time
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any

from pruneguide import (explain, leaf_check, measure, photo_check, photo_prep, render, report,
                        rules, timing, tree_locator, tree_outline, verify)

ROOT = Path(__file__).resolve().parent


@dataclass
class PlanResult:
    status: str = "plan"             # plan · no_tree · too_leafy · too_cluttered · retake
    messages: list[str] = field(default_factory=list)
    season: Any = None
    photo: Any = None                # the prepared photo
    spot: Any = None
    mask: Any = None
    tree_parts: Any = None
    decisions: Any = None
    explanations: Any = None
    plan_image: Any = None
    pdf_path: Path | None = None
    run_dir: Path | None = None


def log(step: int, name: str, file: str, started: float, summary: str) -> None:
    print(f"  [{step:>2}] {name:<22} {file:<15} {time.perf_counter() - started:5.2f}s  {summary}")


def save(run_dir: Path, name: str, data: Any) -> None:
    path = run_dir / name
    if hasattr(data, "save"):                       # PIL image
        data.save(path)
    elif hasattr(data, "model_dump_json"):          # one Pydantic object
        path.write_text(data.model_dump_json(indent=2), encoding="utf-8")
    else:                                           # list of Pydantic objects / plain data
        items = [d.model_dump() if hasattr(d, "model_dump") else d for d in data]
        path.write_text(json.dumps(items, indent=2, default=str), encoding="utf-8")


def analyse_photo(photo: Path | bytes, tree_type: str, today: date | None = None,
                  make_pdf: bool = False) -> PlanResult:
    r = PlanResult(run_dir=ROOT / "logs" / datetime.now().strftime("%Y%m%d-%H%M%S"))
    r.run_dir.mkdir(parents=True, exist_ok=True)
    today = today or date.today()
    print(f"\nPruneGuide · {tree_type} · {today.isoformat()}")

    t = time.perf_counter()
    r.season = timing.check(tree_type, today)
    if r.season.warning:
        r.messages.append(r.season.warning)
    log(1, "Season check", "timing.py", t, r.season.summary)

    t = time.perf_counter()
    image, photo_info = photo_prep.prepare(photo)
    r.photo = image
    log(2, "Prepare photo", "photo_prep.py", t, photo_info)

    t = time.perf_counter()
    r.spot = tree_locator.locate(image)
    log(3, "Locate tree (AI)", "tree_locator.py", t,
        f"{r.spot.method} · foliage {r.spot.foliage} · trunk {r.spot.trunk_points[:1]} · Qwen {r.spot.vlm_seconds:.0f}s")

    t = time.perf_counter()
    leaves = leaf_check.check(r.spot, r.season)
    log(4, "Leaf check", "leaf_check.py", t, leaves.label)
    if leaves.message:
        r.messages.append(leaves.message)
    if leaves.stop:
        return finish(r, leaves.status)

    t = time.perf_counter()
    r.mask = tree_outline.outline(image, r.spot)
    save(r.run_dir, "mask.png", r.mask.image)
    log(5, "Outline tree (AI)", "tree_outline.py", t,
        f"tree {r.mask.tree_share:.0%} of photo · kept {r.mask.kept_share:.0%} of SAM's area · issues {r.mask.issues or '-'}")

    t = time.perf_counter()
    r.tree_parts = measure.build_tree_parts(r.mask, image)
    save(r.run_dir, "tree_parts.json", r.tree_parts)
    log(6, "Detect branches", "measure.py", t, f"{len(r.tree_parts.branches)} parts · clutter {r.tree_parts.clutter_score:.2f}")

    t = time.perf_counter()
    quality = photo_check.check(r.tree_parts)
    log(7, "Clutter + quality", "photo_check.py", t, quality.label)
    if quality.message:
        r.messages.append(quality.message)
    if quality.stop:
        return finish(r, quality.status)

    t = time.perf_counter()
    r.decisions = rules.colour_branches(r.tree_parts, leaves.confidence_factor * quality.confidence_factor,
                                      r.season.tree_type)
    save(r.run_dir, "decisions.json", r.decisions)
    counts = {c: sum(d.colour == c for d in r.decisions) for c in ("red", "yellow", "green")}
    log(8, "Colour branches", "rules.py", t, f"🔴 {counts['red']} · 🟡 {counts['yellow']} · 🟢 {counts['green']}")

    t = time.perf_counter()
    r.explanations = explain.explain_all(r.decisions, r.tree_parts)
    save(r.run_dir, "explanations.json", r.explanations)
    log(9, "Explanations", "explain.py", t, f"{len(r.explanations)} with sources")

    t = time.perf_counter()
    r.plan_image = render.plan_image(image, r.tree_parts, r.decisions, r.mask.mask)
    save(r.run_dir, "plan.png", r.plan_image)
    log(10, "Draw plan", "render.py", t, "plan.png")

    if make_pdf:
        t = time.perf_counter()
        r.pdf_path = report.build_pdf(image, r, r.run_dir)
        log(11, "Build PDF", "report.py", t, r.pdf_path.name)

    return finish(r, "plan")


def finish(r: PlanResult, status: str) -> PlanResult:
    r.status = status
    print(f"\nResult: {status}")
    for message in r.messages:
        print(f"  • {message}")
    print(f"Files: {r.run_dir.relative_to(ROOT)}/")
    return r


def check_result(before: PlanResult, after_photo: Path | bytes) -> Any:
    """Result Checker: the 'after' photo goes through steps 2, 3, 5, 6 once each, then verify.py."""
    image, _ = photo_prep.prepare(after_photo)
    after_spot = tree_locator.locate(image)
    after_mask = tree_outline.outline(image, after_spot)
    after_parts = measure.build_tree_parts(after_mask, image)
    return verify.compare(before.tree_parts, before.decisions, after_parts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the PruneGuide pipeline on one photo, step by step.")
    parser.add_argument("photo", type=Path)
    parser.add_argument("--tree", required=True, help="tree type from data/fruit_trees_types.csv, e.g. apple")
    parser.add_argument("--date", type=date.fromisoformat, help="pretend today is YYYY-MM-DD")
    parser.add_argument("--pdf", action="store_true", help="also build the PDF plan")
    args = parser.parse_args()
    analyse_photo(args.photo, args.tree, today=args.date, make_pdf=args.pdf)

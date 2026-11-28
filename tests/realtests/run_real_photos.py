"""Real-photo check: runs every pipeline step that is built on real tree photos and writes a report.

Not a pass/fail test (that's pytest). This shows HOW WELL each step works on real trees:
what the Tree Finder AI found, the leaf score and decision, the season check, timings,
and where the pipeline stops today.

    python tests/realtests/run_real_photos.py                    # photos in demo/photos/ and tests/photos/
    python tests/realtests/run_real_photos.py --date 2026-02-15  # pretend another date (season check)
    python tests/realtests/run_real_photos.py path/to/folder     # other photos

Tree type comes from the file name (apple, pear, peach, plum, cherry, apricot, quince); default: apple.
Output: tests/realtests/results/<timestamp>/report.md + one overlay picture per photo (gitignored).

Steps are called in the same order as main.py. Unlike main.py, this script catches errors per
step, so one failing photo or unbuilt step doesn't stop the whole report.
"""
from __future__ import annotations

import argparse
import sys
import time
from datetime import date, datetime
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from pruneguide import (explain, leaf_check, measure, photo_check, photo_prep, render,  # noqa: E402
                        rules, timing, tree_finder)

DEFAULT_FOLDERS = [ROOT / "demo" / "photos", ROOT / "tests" / "photos"]
RESULTS = Path(__file__).resolve().parent / "results"
PHOTO_TYPES = {".jpg", ".jpeg", ".png", ".heic", ".webp"}
ICON = {"ok": "✅", "stopped": "⏹", "todo": "🔧", "error": "❌", "skipped": "·"}


def tree_type_from_name(path: Path) -> str:
    name = path.stem.lower()
    return next((t for t in timing.tree_types() if t in name), "apple")


def run_step(record: dict, name: str, fn):
    """Run one step, store status, time and summary. Returns the step's result or None."""
    if record["stopped"]:
        record["steps"].append((name, "skipped", 0.0, ""))
        return None
    start = time.perf_counter()
    try:
        result, summary, stop = fn()
        status = "stopped" if stop else "ok"
        record["stopped"] = stop
    except NotImplementedError:
        result, summary, status = None, "not built yet", "todo"
        record["stopped"] = True
    except Exception as exc:                                       # report, don't crash the report
        result, summary, status = None, f"{type(exc).__name__}: {exc}", "error"
        record["stopped"] = True
    record["steps"].append((name, status, time.perf_counter() - start, summary))
    return result


def overlay(image: Image.Image, mask: np.ndarray | None, title: str) -> Image.Image:
    """Photo with the tree mask in magenta, next to the plain photo, with a title bar."""
    plain = image.copy()
    coloured = np.asarray(image).copy()
    if mask is not None and mask.any():
        coloured[mask] = (0.35 * coloured[mask] + 0.65 * np.array([255, 0, 200])).astype(np.uint8)
    coloured = Image.fromarray(coloured)
    for im in (plain, coloured):
        im.thumbnail((520, 520))
    sheet = Image.new("RGB", (plain.width + coloured.width + 10, max(plain.height, coloured.height) + 34), "white")
    sheet.paste(plain, (0, 34))
    sheet.paste(coloured, (plain.width + 10, 34))
    ImageDraw.Draw(sheet).text((6, 10), title, fill="black")
    return sheet


def check_photo(path: Path, today: date, out_dir: Path) -> dict:
    tree = tree_type_from_name(path)
    record = {"photo": path, "tree": tree, "steps": [], "stopped": False, "image": None, "mask": None}
    ctx: dict = {}

    def s1():
        season = timing.check(tree, today)
        ctx["season"] = season
        return season, season.summary, False

    def s2():
        image, info = photo_prep.prepare(path)
        ctx["image"] = record["image"] = image
        return image, info, False

    def s3():
        m = tree_finder.find_tree(ctx["image"])
        ctx["mask"] = m
        record["mask"] = m.mask
        return m, f"tree {m.tree_share:.0%} of photo · leaf score {m.leaf_score:.2f}", False

    def s4():
        v = leaf_check.check(ctx["mask"].leaf_score, ctx["season"])
        ctx["leaves"] = v
        return v, v.label + (f" — {v.message}" if v.message else ""), v.stop

    def s5():
        parts = measure.build_tree_parts(ctx["mask"], ctx["image"])
        ctx["parts"] = parts
        return parts, f"{len(parts.branches)} parts · clutter {parts.clutter_score:.2f}", False

    def s6():
        v = photo_check.check(ctx["parts"])
        ctx["quality"] = v
        return v, v.label + (f" — {v.message}" if v.message else ""), v.stop

    def s7():
        factor = ctx["leaves"].confidence_factor * ctx["quality"].confidence_factor
        d = rules.colour_branches(ctx["parts"], factor)
        ctx["decisions"] = d
        counts = {c: sum(x.colour == c for x in d) for c in ("red", "yellow", "green")}
        return d, f"🔴 {counts['red']} · 🟡 {counts['yellow']} · 🟢 {counts['green']}", False

    def s8():
        e = explain.explain_all(ctx["decisions"], ctx["parts"])
        return e, f"{len(e)} explanations", False

    def s9():
        img = render.plan_image(ctx["image"], ctx["parts"], ctx["decisions"])
        img.save(out_dir / f"{path.stem}_plan.png")
        return img, f"{path.stem}_plan.png", False

    for name, fn in [("1 Season", s1), ("2 Prepare photo", s2), ("3 Find tree (AI)", s3),
                     ("4 Leaf check", s4), ("5 Detect branches", s5), ("6 Clutter + quality", s6),
                     ("7 Colour branches", s7), ("8 Explanations", s8), ("9 Draw plan", s9)]:
        run_step(record, name, fn)

    if record["image"] is not None:
        mask = record["mask"]
        title = f"{path.name} · {tree} · " + (f"tree {mask.mean():.0%} of photo" if mask is not None else "no mask")
        record["overlay"] = f"{path.stem}_overlay.jpg"
        overlay(record["image"], mask, title).save(out_dir / record["overlay"], quality=88)
    return record


def write_report(records: list[dict], today: date, out_dir: Path) -> Path:
    step_names = [s[0] for s in records[0]["steps"]] if records else []
    lines = [f"# Real-photo check · {datetime.now():%Y-%m-%d %H:%M} · season date {today.isoformat()}", "",
             "✅ ok · ⏹ stopped on purpose (photo not usable) · 🔧 not built yet · ❌ error · · skipped", "",
             "| Photo | Tree | " + " | ".join(step_names) + " |",
             "|---|---|" + "---|" * len(step_names)]
    for r in records:
        cells = [f"{ICON[s]}" for _, s, _, _ in r["steps"]]
        lines.append(f"| `{r['photo'].name}` | {r['tree']} | " + " | ".join(cells) + " |")
    lines.append("")
    for r in records:
        lines += [f"## {r['photo'].name} ({r['tree']})", ""]
        if r.get("overlay"):
            lines += [f"![{r['photo'].name}]({r['overlay']})", "", "Left: photo · right: what the Tree Finder AI kept as our tree (magenta).", ""]
        lines += ["| Step | | Time | Result |", "|---|---|---|---|"]
        for name, status, seconds, summary in r["steps"]:
            lines.append(f"| {name} | {ICON[status]} | {seconds:.2f}s | {summary} |")
        lines.append("")
    report = out_dir / "report.md"
    report.write_text("\n".join(lines), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the built pipeline steps on real photos and write a report.")
    parser.add_argument("folders", nargs="*", type=Path, help="photo folders (default: demo/photos, tests/photos)")
    parser.add_argument("--date", type=date.fromisoformat, default=date.today(), help="season date, YYYY-MM-DD")
    args = parser.parse_args()

    photos = sorted(p for folder in (args.folders or DEFAULT_FOLDERS) if folder.is_dir()
                    for p in folder.iterdir() if p.suffix.lower() in PHOTO_TYPES)
    if not photos:
        sys.exit("No photos found.")
    out_dir = RESULTS / datetime.now().strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True)

    records = []
    for path in photos:
        print(f"\n{path.name}")
        record = check_photo(path, args.date, out_dir)
        for name, status, seconds, summary in record["steps"]:
            if status != "skipped":
                print(f"  {ICON[status]} {name:<20} {seconds:5.2f}s  {summary}")
        records.append(record)
    report = write_report(records, args.date, out_dir)
    print(f"\nReport: {report.relative_to(ROOT)}")


if __name__ == "__main__":
    main()

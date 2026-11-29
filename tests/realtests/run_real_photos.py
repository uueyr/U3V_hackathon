"""Real-photo check: runs every pipeline step that is built on real tree photos and writes a report.

Not a pass/fail test (that's pytest). This shows HOW WELL each step works on real trees:
which tree was found (SegFormer + Qwen), the foliage verdict, SAM 2's outline after the colour
clean-up, the season check, timings,
and where the pipeline stops today.

    python tests/realtests/run_real_photos.py                    # photos in demo/trees/ and tests/photos/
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
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from pruneguide import (explain, leaf_check, measure, photo_check, photo_prep, render,  # noqa: E402
                        rules, timing, tree_locator, tree_outline)

DEFAULT_FOLDERS = [ROOT / "demo" / "trees", ROOT / "tests" / "photos"]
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


def overlay(image: Image.Image, tree_mask, title: str) -> Image.Image:
    """Plain photo next to the outline: structure magenta, thin growth cyan, shoot-group cut points yellow."""
    plain = image.copy()
    coloured = np.asarray(image).copy()
    if tree_mask is not None:
        thin = tree_mask.mask & ~tree_mask.structure
        for part, colour in ((tree_mask.structure, (255, 0, 200)), (thin, (0, 200, 255))):
            coloured[part] = (0.3 * coloured[part] + 0.7 * np.array(colour)).astype(np.uint8)
    coloured = Image.fromarray(coloured)
    if tree_mask is not None:
        draw, r = ImageDraw.Draw(coloured), max(4, image.width // 150)
        for g in tree_mask.shoot_groups:
            draw.ellipse([g.base[0] - r, g.base[1] - r, g.base[0] + r, g.base[1] + r], fill=(255, 230, 0), outline="black")
    for im in (plain, coloured):
        im.thumbnail((520, 520))
    sheet = Image.new("RGB", (plain.width + coloured.width + 10, max(plain.height, coloured.height) + 34), "white")
    sheet.paste(plain, (0, 34))
    sheet.paste(coloured, (plain.width + 10, 34))
    ImageDraw.Draw(sheet).text((6, 10), title, fill="black")
    return sheet


ROLE_COLOURS = {"trunk": (130, 70, 20), "leader": (0, 90, 255), "scaffold": (255, 120, 0),
                "side": (0, 170, 80), "twig": (150, 150, 150), "shoot_group": (0, 200, 255)}


def branch_picture(image: Image.Image, parts, tree=None) -> Image.Image:
    """What measure.py found: one line per branch, coloured by role, with its number and angle;
    shoot groups as thin cyan arrows from their cut point (yellow dot)."""
    faded = (np.asarray(image) * 0.55 + 255 * 0.45).astype(np.uint8)
    unit = max(image.size) / 800
    if tree is not None:                                  # the whole mask, one pale colour
        faded[tree.mask] = (0.45 * faded[tree.mask] + 0.55 * np.array((215, 80, 200))).astype(np.uint8)
    pic = Image.fromarray(faded)
    draw = ImageDraw.Draw(pic)
    width = max(2, round(2.0 * unit))
    for b in parts.branches:                              # chunk: its short shoots, all light blue
        for shoot in b.shoots:
            draw.line(shoot, fill=ROLE_COLOURS["shoot_group"], width=width)
    for b in parts.branches:                              # every other branch: its own line
        if b.role not in ("shoot_group", "twig"):
            draw.line(b.points, fill="white", width=width + max(2, round(1.4 * unit)))
            draw.line(b.points, fill=ROLE_COLOURS[b.role], width=width)
    r = max(3, round(3.2 * unit))
    for b in parts.branches:                              # yellow dot: where the chunk would be cut
        if b.role == "shoot_group":
            x, y = b.points[0]
            draw.ellipse([x - r, y - r, x + r, y + r], fill=(255, 220, 0), outline="black")
    font = ImageFont.load_default(size=max(10, round(10 * unit)))
    for b in parts.branches:
        if b.role not in ("shoot_group", "twig"):
            x, y = b.points[len(b.points) // 2]
            label = f"{b.id} {b.angle_from_vertical:.0f}°" + ("?" if b.confidence < 1 else "")
            draw.text((x + 2, y), label, fill="black", font=font, stroke_width=2, stroke_fill="white")
    pic.thumbnail((1100, 1100))
    return pic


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
        spot = tree_locator.locate(ctx["image"])
        ctx["spot"] = spot
        return spot, (f"{spot.method} · foliage {spot.foliage} · tree found {spot.tree_found} · "
                      f"Qwen {spot.vlm_seconds:.0f}s"), False

    def s4():
        v = leaf_check.check(ctx["spot"], ctx["season"])
        ctx["leaves"] = v
        return v, v.label + (f" — {v.message}" if v.message else ""), v.stop

    def s4b():
        m = tree_outline.outline(ctx["image"], ctx["spot"])
        ctx["mask"] = m
        record["mask"] = m
        return m, (f"tree {m.tree_share:.0%} of photo · kept {m.kept_share:.0%} of SAM's area · "
                   f"structure {m.structure.mean():.0%} · {len(m.shoot_groups)} shoot groups · "
                   f"issues {', '.join(m.issues) or '-'}"), False

    def s5():
        parts = measure.build_tree_parts(ctx["mask"], ctx["image"])
        ctx["parts"] = parts
        (out_dir / "branches").mkdir(exist_ok=True)
        record["branches"] = f"branches/{path.stem}_branches.jpg"
        right = branch_picture(ctx["image"], parts, ctx["mask"])
        left = ctx["image"].copy()
        left.thumbnail(right.size)
        pair = Image.new("RGB", (left.width + right.width + 12, right.height), "white")
        pair.paste(left, (0, 0))
        pair.paste(right, (left.width + 12, 0))
        pair.save(out_dir / record["branches"], quality=88)                  # photo | branches
        roles = {r: sum(b.role == r for b in parts.branches) for r in ROLE_COLOURS}
        return parts, (" · ".join(f"{n} {r}" for r, n in roles.items() if n) + f" · clutter {parts.clutter_score:.2f}"
                       + (f" · issues {', '.join(parts.quality_issues)}" if parts.quality_issues else "")), False

    def s6():
        v = photo_check.check(ctx["parts"])
        ctx["quality"] = v
        return v, v.label + (f" — {v.message}" if v.message else ""), v.stop

    def s7():
        factor = ctx["leaves"].confidence_factor * ctx["quality"].confidence_factor
        d = rules.colour_branches(ctx["parts"], factor, tree)
        ctx["decisions"] = d
        counts = {c: sum(x.colour == c for x in d) for c in ("red", "yellow", "green")}
        return d, f"🔴 {counts['red']} · 🟡 {counts['yellow']} · 🟢 {counts['green']}", False

    def s8():
        e = explain.explain_all(ctx["decisions"], ctx["parts"])
        return e, f"{len(e)} explanations", False

    def s9():
        img = render.plan_image(ctx["image"], ctx["parts"], ctx["decisions"], ctx["mask"].mask)
        (out_dir / "plan").mkdir(exist_ok=True)
        record["plan"] = f"plan/{path.stem}_plan.jpg"
        left = ctx["image"].copy()
        right = img.copy()
        for picture in (left, right):
            picture.thumbnail((1100, 1100))
        pair = Image.new("RGB", (left.width + right.width + 12, right.height), "white")
        pair.paste(left, (0, 0))
        pair.paste(right, (left.width + 12, 0))
        pair.save(out_dir / record["plan"], quality=90)                      # photo | plan
        return img, record["plan"], False

    for name, fn in [("1 Season", s1), ("2 Prepare photo", s2), ("3 Locate tree (AI)", s3),
                     ("4 Leaf check", s4), ("5 Outline tree (AI)", s4b), ("6 Detect branches", s5),
                     ("7 Clutter + quality", s6), ("8 Colour branches", s7), ("10 Draw plan", s9),
                     ("9 Explanations", s8)]:
        run_step(record, name, fn)

    if record["image"] is not None:
        mask = record["mask"]
        title = f"{path.name} · {tree} · " + (f"tree {mask.tree_share:.0%} of photo" if mask is not None else "no outline")
        (out_dir / "outline").mkdir(exist_ok=True)
        record["overlay"] = f"outline/{path.stem}_overlay.jpg"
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
            lines += [f"![{r['photo'].name}](<{r['overlay']}>)", "", "Left: photo · right: our tree after SAM 2 + colour clean-up: structure (branches) magenta, thin growth cyan, shoot-group cut points yellow.", ""]
        if r.get("plan"):
            lines += [f"![plan](<{r['plan']}>)", "", "Left: photo · right: the plan (red cut · yellow be careful · green keep).", ""]
        if r.get("branches"):
            lines += [f"![branches](<{r['branches']}>)", "", "Left: photo · right: mask (pale) with one line per branch: trunk brown · leader blue · main limbs orange · side green. Light blue = chunk of short shoots, yellow dot = where it would be cut. ? = less certain.", ""]
        lines += ["| Step | | Time | Result |", "|---|---|---|---|"]
        for name, status, seconds, summary in r["steps"]:
            lines.append(f"| {name} | {ICON[status]} | {seconds:.2f}s | {summary} |")
        lines.append("")
    report = out_dir / "report.md"
    report.write_text("\n".join(lines), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the built pipeline steps on real photos and write a report.")
    parser.add_argument("folders", nargs="*", type=Path, help="photo folders (default: demo/trees, tests/photos)")
    parser.add_argument("--date", type=date.fromisoformat, default=date.today(), help="season date, YYYY-MM-DD")
    parser.add_argument("--no-vlm", action="store_true", help="skip Qwen: much faster, leaves not checked")
    args = parser.parse_args()
    if args.no_vlm:                              # fast run: no Qwen (foliage "not checked")
        tree_locator._ask_vlm = lambda image: (None, None, 0.0)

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
                print(f"  {ICON[status]} {name:<22} {seconds:5.2f}s  {summary}")
        records.append(record)
    report = write_report(records, args.date, out_dir)
    print(f"\nReport: {report.relative_to(ROOT)}")


if __name__ == "__main__":
    main()

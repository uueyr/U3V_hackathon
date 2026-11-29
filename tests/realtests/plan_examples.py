"""Plan examples: what to cut, what to keep, what isn't sure, and why, for every demo photo.

    python tests/realtests/plan_examples.py            # all photos in demo/ (without Qwen: fast)

Output: tests/realtests/results/results_rules/ (gitignored): one "photo | plan" picture per photo + report.md.
Texts and guide sources come from explain.py.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from PIL import Image  # noqa: E402

from pruneguide import explain, measure, parameters as P, photo_check, photo_prep, render, rules  # noqa: E402
from pruneguide import tree_locator, tree_outline  # noqa: E402
from pruneguide.models import TreeSpot  # noqa: E402

OUT = Path(__file__).resolve().parent / "results" / "results_rules"
ICON = {"red": "🔴", "yellow": "🟡", "green": "🟢"}


def what_to_do(e) -> str:
    """The user-facing action of one explanation."""
    if e.check is None:
        return e.how
    return f"Check: {e.check} Yes → {e.if_yes} No → {e.if_no}"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    photos, seen = [], set()
    for f in sorted((ROOT / "demo").rglob("*")):
        if f.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"} and f.name not in seen:
            seen.add(f.name)
            photos.append(f)
    rows, sections = [], []
    for f in photos:
        try:
            image, _ = photo_prep.prepare(f)
        except photo_prep.PhotoError as e:
            rows.append(f"| {f.name} | - | - | - | rejected: too small |")
            continue
        shapes = tree_locator._tree_shapes(image)
        if not shapes:
            rows.append(f"| {f.name} | - | - | - | rejected: no tree found |")
            continue
        shape = tree_locator._pick_shape(shapes, None)
        spot = TreeSpot(True, tree_locator._trunk_points(shape), shape, "bare", "no-qwen")
        tree = tree_outline.outline(image, spot)
        parts = measure.build_tree_parts(tree, image)
        quality = photo_check.check(parts)
        decisions = rules.colour_branches(parts, quality.confidence_factor, "apple")
        by_id = {b.id: b for b in parts.branches}
        explained = {e.branch_id: e for e in explain.explain_all(decisions, parts)}
        shown = [d for d in decisions if by_id[d.branch_id].role != "twig"]
        count = {c: sum(d.colour == c for d in shown) for c in ICON}

        plan = render.plan_image(image, parts, decisions, tree.mask)
        left = image.copy()
        for picture in (left, plan):
            picture.thumbnail((1100, 1100))
        pair = Image.new("RGB", (left.width + plan.width + 12, plan.height), "white")
        pair.paste(left, (0, 0))
        pair.paste(plan, (left.width + 12, 0))
        name = f"{f.stem}_plan.jpg"
        pair.save(OUT / name, quality=90)

        status = (f"app would reject: {quality.label}" if quality.stop
                  else "very dense: limbs only" if "dense_crown" in parts.quality_issues else "ok")
        rows.append(f"| {f.name} | {count['red']} | {count['yellow']} | {count['green']} | {status} |")

        section = [f"## {f.name}", "", f"![{f.stem}](<{name}>)", "",
                   f"🔴 {count['red']} · 🟡 {count['yellow']} · 🟢 {count['green']} · {status}"
                   + (f" · {quality.message}" if quality.message else ""), ""]
        for colour, title in (("red", "Cut"), ("yellow", "Not sure: be careful")):
            chosen = sorted((d for d in shown if d.colour == colour), key=lambda d: -d.cut_certainty)
            if not chosen:
                continue
            section += [f"### {ICON[colour]} {title}", "", "| Nr. | Certainty | Why | What to do | Source |",
                        "|---|---|---|---|---|"]
            for d in chosen:
                e = explained[d.branch_id]
                section.append(f"| {d.branch_id} | {d.cut_certainty:.0%} | {d.reason_short} | "
                               f"{what_to_do(e)} | {'; '.join(s.label() for s in e.sources)} |")
            section.append("")
        keep: dict[str, int] = {}
        for d in shown:
            if d.colour == "green":
                keep[d.reason_short] = keep.get(d.reason_short, 0) + 1
        section += ["### 🟢 Keep", "", "| Why | Branches |", "|---|---|"]
        section += [f"| {why} | {n} |" for why, n in sorted(keep.items(), key=lambda x: -x[1])] + [""]
        sections += section
        print(f"{f.name}: red {count['red']} yellow {count['yellow']} green {count['green']} · {status}", flush=True)

    head = ["# Plan examples", "",
            f"Cut threshold: {P.RED_FROM:.0%}. Run **without Qwen** (no leaf check), every photo treated as an apple tree.",
            "Nobody has checked these decisions against a gardener yet.", "",
            "| Photo | 🔴 | 🟡 | 🟢 | Status |", "|---|---|---|---|---|"]
    (OUT / "report.md").write_text("\n".join(head + rows + [""] + sections), encoding="utf-8")
    print(f"Report: {(OUT / 'report.md').relative_to(ROOT)}")


if __name__ == "__main__":
    main()

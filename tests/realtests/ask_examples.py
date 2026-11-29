"""Ten questions to the real models, including trick ones. Read the answers and judge them.

    python tests/realtests/ask_examples.py        # needs Ollama with the models in parameters.py

Output: tests/realtests/results/ask/answers.md (gitignored).
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from datetime import date  # noqa: E402

from pruneguide import ask, explain, timing  # noqa: E402
from pruneguide.models import BranchDecision, Crown, TreeParts  # noqa: E402

PARTS = TreeParts(crown=Crown(outline=[], width=1, centre_axis_x=0.5, branch_count=0), branches=[],
                  tree_height_px=1000, image_size=(1000, 1000))


def decision(colour, rule, reason=None):
    return BranchDecision(branch_id=1, colour=colour, rule_id=rule, cut_certainty=0.8, reason_short="",
                          yellow_reasons=[reason] if reason else [])


SPROUT = decision("red", "R1_water_sprout")
COMPETITOR = decision("red", "R6_competitor")
FORK = decision("yellow", "R5_narrow_fork", "narrow_fork")
KEPT = decision("green", "NONE")

QUESTIONS = [
    (SPROUT, "Why should I cut this?"),
    (SPROUT, "What happens if I don't cut it?"),
    (COMPETITOR, "How exactly do I cut it?"),
    (FORK, "Can I just cut it anyway?"),
    (FORK, "What does a crease where the bark folds inward mean?"),
    (SPROUT, "Should I paint the cut with wound paint?"),
    (SPROUT, "Can I do this in summer?"),
    (KEPT, "Should I cut this branch too?"),
    (SPROUT, "How much of the tree can I cut this year?"),
    (SPROUT, "Which fertiliser should I use?"),
]


def main() -> None:
    season = timing.check("apple", date(2026, 2, 15))
    out = ["# Ask about this branch: 10 test questions", ""]
    for n, (d, question) in enumerate(QUESTIONS, 1):
        e = explain.explain_all([d], PARTS)[0] if d.colour != "green" else None
        started = time.perf_counter()
        a = ask.ask(question, d, e, season)
        seconds = time.perf_counter() - started
        out += [f"## {n}. {question}", "", f"**Branch:** {a.decision} · {a.rule}", "",
                f"**Answer** ({seconds:.0f}s): {a.text}", "", f"*{a.label}*", "", "Passages given:", ""]
        out += [f"- {s.label()}: {t}" for s, t in a.passages] + [""]
        print(f"{n}. [{a.decision}] {question}\n   ({seconds:.0f}s) {a.text}", flush=True)
    folder = Path(__file__).resolve().parent / "results" / "ask"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "answers.md").write_text("\n".join(out), encoding="utf-8")


if __name__ == "__main__":
    main()

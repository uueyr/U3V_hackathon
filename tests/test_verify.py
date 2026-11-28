"""verify.py: 'after' photo vs plan → checklist and verdict.  (not built yet: spec tests)"""
from __future__ import annotations

from conftest import make_tree_parts, not_built, sample_branches

from pruneguide import verify
from pruneguide.models import BranchDecision


def plan():
    return [BranchDecision(branch_id=b.id, colour="red" if b.id == 5 else "green", rule_id="R",
                           cut_certainty=0.9 if b.id == 5 else 0.0, reason_short="")
            for b in sample_branches()]


@not_built
def test_red_branch_removed_means_done():
    after = make_tree_parts([b for b in sample_branches() if b.id != 5])
    assert verify.compare(make_tree_parts(), plan(), after).verdict == "DONE"


@not_built
def test_red_branch_still_there_means_partial():
    assert verify.compare(make_tree_parts(), plan(), make_tree_parts()).verdict == "PARTIAL"


@not_built
def test_green_branch_removed_means_problems():
    after = make_tree_parts([b for b in sample_branches() if b.id not in (5, 10)])
    assert verify.compare(make_tree_parts(), plan(), after).verdict == "PROBLEMS"

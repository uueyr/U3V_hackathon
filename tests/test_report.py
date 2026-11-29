"""Step 11 · report.py: the saved PDF plan."""
from __future__ import annotations

from datetime import date
from types import SimpleNamespace

from PIL import Image
from pypdf import PdfReader

from backend import explain, report, rules, timing


def plan(tree_parts, season):
    decisions = rules.colour_branches(tree_parts)
    explanations = explain.explain_all(decisions, tree_parts)
    return SimpleNamespace(season=season, tree_parts=tree_parts, decisions=decisions, explanations=explanations,
                           plan_image=Image.new("RGB", tree_parts.image_size), mask=None, messages=[])


def text_of(path):
    return " ".join(" ".join(page.extract_text() for page in PdfReader(path).pages).split())


def test_builds_a_pdf_with_dates_branches_and_questions(tmp_path, tree_parts, apple_winter):
    chats = [{"branch": 5, "question": "Why cut it?", "rule": "Rule 1", "decision": "Cut", "text": "It shades.",
              "label": "AI answer", "sources": ["Some Guide, p.3"]}]
    path = report.build_pdf(Image.new("RGB", tree_parts.image_size), plan(tree_parts, apple_winter), tmp_path,
                            chats, {5})
    text = text_of(path)
    assert path.read_bytes()[:4] == b"%PDF"
    assert "When to cut" in text and "January" in text and "Branch 5: Cut" in text and "Cut done: yes" in text
    assert "Why cut it?" in text and "It shades." in text and "Marked by the rules" in text


def test_a_pdf_without_a_tree_type_has_no_cutting_dates(tmp_path, tree_parts):
    result = plan(tree_parts, timing.check(timing.UNSPECIFIED, date(2026, 11, 29)))
    path = report.build_pdf(Image.new("RGB", tree_parts.image_size), result, tmp_path)
    text = text_of(path)
    assert "not specified" in text and "When to cut" not in text and "No questions were asked." in text

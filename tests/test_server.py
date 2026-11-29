"""server.py: every request of the web app.

The pipeline is replaced by a hand-made result, so these run in seconds without any model.
"""
from __future__ import annotations

import io
import re
import urllib.error
from datetime import date
from pathlib import Path

import numpy as np
import pytest
from conftest import make_tree_parts
from fastapi.testclient import TestClient
from PIL import Image
from pypdf import PdfReader

import main
import server
from backend import ask, explain, render, rules, texts, timing
from backend import parameters as P
from backend.models import TreeMask

ROOT = Path(__file__).resolve().parents[1]


def fake_result(tree="apple"):
    parts = make_tree_parts()
    photo = Image.new("RGB", parts.image_size, (125, 175, 235))
    mask = np.zeros((parts.image_size[1], parts.image_size[0]), bool)
    mask[650:1150, 480:520] = True
    decisions = rules.colour_branches(parts, tree_type=tree)
    return main.PlanResult(
        season=timing.check(tree, date(2026, 2, 15)), photo=photo, tree_parts=parts, decisions=decisions,
        explanations=explain.explain_all(decisions, parts),
        mask=TreeMask(mask, mask, mask, [], photo, float(mask.mean()), (500, 1140), 1.0, True, [], "test"),
        plan_image=render.plan_image(photo, parts, decisions, mask))


@pytest.fixture
def web(monkeypatch):
    server.results.clear()
    monkeypatch.setattr(main, "analyse_photo", lambda data, tree, **kw: fake_result(tree))
    ask._index.cache_clear()
    monkeypatch.setattr(ask, "_embed", lambda inputs: np.ones((len(inputs), 3), np.float32) / np.sqrt(3))
    monkeypatch.setattr(ask, "_generate", lambda prompt: "It shades the tree.")
    yield TestClient(server.app)
    ask._index.cache_clear()
    server.results.clear()


def upload(web, tree="apple", content=b"photo"):
    return web.post("/api/analyse", data={"tree": tree}, files={"photo": ("a.jpg", content, "image/jpeg")})


@pytest.fixture
def plan(web):
    return upload(web).json()


def first(plan, colour):
    return next(b["number"] for b in plan["branches"] if b["colour"] == colour)


# ── the page ─────────────────────────────────────────────────────────────────
def test_the_page_and_its_files_are_served(web):
    assert "PruneGuide" in web.get("/").text
    assert web.get("/app.js").status_code == web.get("/style.css").status_code == 200


def test_every_element_the_script_uses_is_in_the_page():
    script = (ROOT / "frontend" / "app.js").read_text(encoding="utf-8")
    page = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    for name in set(re.findall(r"\$\('#([a-z-]+)'\)", script)):
        assert f'id="{name}"' in page, name


def test_the_tree_list_matches_the_pruning_calendar():
    page = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    offered = set(re.findall(r'<option value="([a-z]+)"', page))
    assert offered == set(timing.tree_types()) | {timing.UNSPECIFIED}


def test_info_lists_trees_and_photo_tips(web):
    info = web.get("/api/info").json()
    assert info["trees"] == timing.tree_types() and info["photo_tips"] == texts.PHOTO_TIPS


# ── examples ─────────────────────────────────────────────────────────────────
def test_examples_are_listed_and_served_full_and_small(web, tmp_path, monkeypatch):
    Image.new("RGB", (900, 1200), "white").save(tmp_path / "picture1.png")
    (tmp_path / "notes.txt").write_text("not a photo")
    monkeypatch.setattr(server, "EXAMPLES", tmp_path)
    assert [e["name"] for e in web.get("/api/examples").json()] == ["picture1.png"]
    full = web.get("/api/examples/picture1.png")
    small = web.get("/api/examples/picture1.png?small=true")
    assert full.content == (tmp_path / "picture1.png").read_bytes()
    assert max(Image.open(io.BytesIO(small.content)).size) <= 320
    for bad in ("nothing.png", "notes.txt", "..%2Fmain.py"):
        assert web.get(f"/api/examples/{bad}").status_code == 404


def test_without_an_examples_folder_the_list_is_empty(web, tmp_path, monkeypatch):
    monkeypatch.setattr(server, "EXAMPLES", tmp_path / "missing")
    assert web.get("/api/examples").json() == []


# ── analyse ──────────────────────────────────────────────────────────────────
def test_analyse_returns_pictures_and_the_branches_to_act_on(web, plan):
    assert plan["status"] == "plan" and plan["run_id"]
    for key in ("image", "mask_image", "photo_image"):
        assert plan[key].startswith("data:image/jpeg;base64,")
    assert plan["branches"] and all(b["colour"] != "green" and b["why"] and b["sources"] for b in plan["branches"])
    assert all(b["how"] for b in plan["branches"] if b["colour"] == "red")


def test_analyse_refuses_bad_input_with_a_message(web, monkeypatch):
    assert upload(web, tree="banana").status_code == 400
    monkeypatch.setattr(server, "MAX_UPLOAD_BYTES", 3)
    assert "too large" in upload(web, content=b"1234").json()["detail"]


def test_an_unreadable_photo_gives_its_own_message(web, monkeypatch):
    def refuse(data, tree, **kw):
        server.photo_prep.prepare(data)
    monkeypatch.setattr(main, "analyse_photo", refuse)
    response = upload(web, content=b"hello")
    assert response.status_code == 400 and "isn't a photo" in response.json()["detail"]


def test_a_crash_gives_a_friendly_message_not_the_details(web, monkeypatch):
    def broken(data, tree, **kw):
        raise RuntimeError("secret internal detail")
    monkeypatch.setattr(main, "analyse_photo", broken)
    response = upload(web)
    assert response.status_code == 500 and "secret" not in response.text


def test_only_a_few_plans_are_kept(web):
    ids = [upload(web).json()["run_id"] for _ in range(server.KEEP_RESULTS + 2)]
    assert list(server.results) == ids[-server.KEEP_RESULTS:]


# ── the user's changes ───────────────────────────────────────────────────────
def post(web, path, plan, **body):
    return web.post(path, json={"run_id": plan["run_id"], **body})


def card(response, number):
    return next(b for b in response.json()["branches"] if b["number"] == number)


def test_a_branch_can_be_marked_red_or_green_and_undone(web, plan):
    yellow, red = first(plan, "yellow"), first(plan, "red")
    assert card(post(web, "/api/mark", plan, branch=yellow, choice="cut"), yellow)["label"] == texts.MARKED_LABEL
    kept = card(post(web, "/api/mark", plan, branch=red, choice="keep"), red)
    assert kept["colour"] == "green" and kept["label"] == texts.KEPT_LABEL
    assert card(post(web, "/api/mark", plan, branch=red, choice=None), red)["colour"] == "red"
    assert card(post(web, "/api/mark", plan, branch=yellow, choice=None), yellow)["colour"] == "yellow"


def test_only_listed_branches_can_be_marked(web, plan):
    assert post(web, "/api/mark", plan, branch=0, choice="cut").status_code == 400       # the trunk
    assert post(web, "/api/mark", plan, branch=999, choice="cut").status_code == 400
    assert post(web, "/api/mark", plan, branch=first(plan, "red"), choice="maybe").status_code == 422


def test_a_height_limit_adds_yellow_branches_and_can_be_removed(web, plan):
    lowered = post(web, "/api/height", plan, limit=0.2).json()
    assert any(b["rule"] == texts.RULE_NAMES["R8_too_tall"] for b in lowered["branches"])
    restored = post(web, "/api/height", plan, limit=None).json()
    assert [b["number"] for b in restored["branches"]] == [b["number"] for b in plan["branches"]]
    assert post(web, "/api/height", plan, limit=3).status_code == 422


def test_marking_too_much_warns(web, plan, monkeypatch):
    monkeypatch.setattr(P, "MAX_REMOVAL_SHARE", 0.0)
    response = post(web, "/api/mark", plan, branch=first(plan, "yellow"), choice="cut").json()
    assert texts.TOO_MUCH_MARKED in response["messages"]


# ── questions and PDF ────────────────────────────────────────────────────────
def test_a_question_is_answered_with_its_rule_and_passages(web, plan):
    answer = post(web, "/api/ask", plan, branch=first(plan, "red"), question="Why cut it?").json()
    assert answer["text"] == "It shades the tree." and answer["rule"] and answer["passages"]
    assert answer["label"] == texts.ASK_LABEL
    assert post(web, "/api/ask", plan, branch=first(plan, "red"), question="   ").status_code == 400


def test_without_ollama_a_question_still_shows_passages(web, plan, monkeypatch):
    def down(*_):
        raise urllib.error.URLError("not running")
    monkeypatch.setattr(ask, "_embed", down)
    answer = post(web, "/api/ask", plan, branch=first(plan, "red"), question="Why?").json()
    assert answer["text"] == texts.ASK_OFFLINE and answer["passages"]


def test_the_pdf_holds_the_plan_as_it_is_now(web, plan):
    red, yellow = first(plan, "red"), first(plan, "yellow")
    post(web, "/api/ask", plan, branch=red, question="Why cut it?")
    post(web, "/api/mark", plan, branch=yellow, choice="cut")
    response = post(web, "/api/pdf", plan, done=[red])
    assert response.headers["content-type"] == "application/pdf" and "pruning-plan.pdf" in response.headers["content-disposition"]
    text = " ".join(" ".join(p.extract_text() for p in PdfReader(io.BytesIO(response.content)).pages).split())
    assert "Why cut it?" in text and "Cut done: yes" in text and "Marked by you" in text


@pytest.mark.parametrize("path, body", [("/api/mark", {"branch": 1, "choice": "cut"}), ("/api/height", {"limit": 0.2}),
                                        ("/api/ask", {"branch": 1, "question": "?"}), ("/api/pdf", {})])
def test_an_old_or_unknown_plan_says_to_analyse_again(web, path, body):
    response = web.post(path, json={"run_id": "gone", **body})
    assert response.status_code == 404 and "again" in response.json()["detail"]

"""PruneGuide web app: serves the page in frontend/ and runs the pipeline on this computer.

    .venv/bin/python server.py          # then open http://localhost:8000

Seven requests:
    GET  /api/info      tree types and photo tips
    GET  /api/examples  the example photos in examples/ (and /api/examples/<name> for one)
    POST /api/analyse   photo + tree type → main.analyse_photo() → plan picture and branches
    POST /api/ask       a question about one branch → backend/ask.py
    POST /api/mark      the user marks a branch red or green (or undoes it) → plan drawn again
    POST /api/height    the user's height line → branches above it turn yellow → plan drawn again
    POST /api/pdf       the plan as it is now, with the questions asked and the ticked cuts → PDF

Only this computer can reach it (127.0.0.1). One photo is analysed at a time (8 GB of memory).
Errors are caught here and turned into a message for the user (main.py never catches them).
"""
from __future__ import annotations

import base64
import io
import tempfile
import threading
import traceback
import uuid
from collections import OrderedDict
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Literal

import numpy as np
import uvicorn
from fastapi import FastAPI, Form, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image
from pydantic import BaseModel, Field

import main
from backend import ask, explain, photo_prep, render, report, rules, texts, timing
from backend import parameters as P
from backend.photo_prep import PhotoError

ROOT = Path(__file__).resolve().parent
EXAMPLES = ROOT / "examples"           # photos offered under "Examples"
MAX_UPLOAD_BYTES = 30 * 1024 * 1024
KEEP_RESULTS = 5                       # recent plans kept in memory, for the questions

@dataclass
class Run:
    """One analysed photo and what the user changed since."""
    result: main.PlanResult
    base: list                                          # decisions as analysed, never changed
    marks: dict = field(default_factory=dict)           # branch id → "cut" or "keep"
    limit: float | None = None                          # height line, share of the picture from the top
    chats: list = field(default_factory=list)           # every question asked and its answer, for the PDF


app = FastAPI(title="PruneGuide")
results: OrderedDict[str, Run] = OrderedDict()
busy = threading.Lock()


@app.get("/api/info")
def info() -> dict:
    return {"trees": timing.tree_types(), "photo_tips": texts.PHOTO_TIPS}


def example_files() -> list[Path]:
    if not EXAMPLES.is_dir():
        return []
    return sorted(f for f in EXAMPLES.iterdir() if f.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp", ".heic"))


@app.get("/api/examples")
def examples() -> list[dict]:
    return [{"name": f.name, "tree": P.EXAMPLE_TREE_TYPES.get(f.name, P.EXAMPLE_TREE_TYPE),
             "note": texts.EXAMPLE_NOTES.get(f.name)} for f in example_files()]


@app.get("/api/examples/{name}")
def example(name: str, small: bool = False) -> Response:
    """One example photo; small=true gives the thumbnail. Only files from the list can be asked for."""
    path = next((f for f in example_files() if f.name == name), None)
    if path is None:
        raise HTTPException(404, "There is no such example.")
    if not small:
        return FileResponse(path)
    picture = photo_prep.prepare(path)[0]
    picture.thumbnail((320, 320))
    buffer = io.BytesIO()
    picture.save(buffer, "JPEG", quality=85)
    return Response(buffer.getvalue(), media_type="image/jpeg")


@app.post("/api/analyse")
def analyse(photo: UploadFile, tree: str = Form()) -> dict:
    data = photo.file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(400, "This file is too large. Please upload one photo under 30 MB.")
    if tree != timing.UNSPECIFIED and tree not in timing.tree_types():
        raise HTTPException(400, "Please choose a tree type.")
    try:
        with busy:
            result = main.analyse_photo(data, tree)
    except PhotoError as error:
        raise HTTPException(400, str(error)) from None
    except Exception:
        traceback.print_exc()          # the terminal shows where it failed
        raise HTTPException(500, "Something went wrong with this photo. Please try another one.") from None
    run_id = uuid.uuid4().hex
    results[run_id] = Run(result, [d.model_copy(deep=True) for d in result.decisions or []])
    while len(results) > KEEP_RESULTS:
        results.popitem(last=False)
    return {"run_id": run_id, **view(result)}


def as_data_url(image: Image.Image) -> str:
    picture = image.copy()
    picture.thumbnail((1600, 1600))
    buffer = io.BytesIO()
    picture.save(buffer, "JPEG", quality=90)
    return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode()


def mask_picture(result: main.PlanResult) -> Image.Image:
    """The photo with what was recognised as the tree painted pink."""
    painted = np.asarray(result.photo).copy()
    painted[result.mask.mask] = (255, 0, 200)
    return Image.fromarray(painted)


def view(result: main.PlanResult) -> dict:
    """A PlanResult as the page needs it."""
    out = {"status": result.status, "messages": result.messages, "image": None, "mask_image": None,
           "photo_image": None, "counts": None, "branches": [], "dead_wood_tip": texts.DEAD_WOOD_TIP,
           "thin_note": texts.THIN_RED_NOTE if P.PAINT_UNMARKED_RED else None}
    if result.mask is not None:                 # also when the photo was refused: it shows why
        out["mask_image"] = as_data_url(mask_picture(result))
        out["photo_image"] = as_data_url(result.photo)
    if result.plan_image is None:
        return out
    out["image"] = as_data_url(result.plan_image)
    out["counts"] = {c: sum(d.colour == c for d in result.decisions) for c in ("red", "yellow", "green")}
    explained = {e.branch_id: e for e in result.explanations}
    shown = sorted((d for d in result.decisions if d.colour != "green" or d.user_choice),
                   key=lambda d: (bool(d.yellow_reasons), d.branch_id))                # marking doesn't reorder
    for d in shown:
        e = explained[d.branch_id]
        label = {"cut": texts.MARKED_LABEL, "keep": texts.KEPT_LABEL}.get(d.user_choice, texts.COLOUR_LABEL[d.colour])
        out["branches"].append({
            "number": d.branch_id, "colour": d.colour, "choice": d.user_choice, "label": label,
            "rule": texts.RULE_NAMES[d.rule_id], "why": e.why, "check": e.check, "if_yes": e.if_yes,
            "if_no": e.if_no, "how": e.how or (texts.HOW_TO_CUT if d.user_choice == "cut" else None), "sources": list(dict.fromkeys(s.label() for s in e.sources))})
    return out


class Question(BaseModel):
    run_id: str
    branch: int
    question: str


def find(run_id: str) -> Run:
    run = results.get(run_id)
    if run is None or run.result.decisions is None:
        raise HTTPException(404, "This plan is no longer available. Please analyse the photo again.")
    return run


@app.post("/api/ask")
def answer(q: Question) -> dict:
    run = find(q.run_id)
    result = run.result
    decision = next((d for d in result.decisions if d.branch_id == q.branch), None)
    text = q.question.strip()[:300]
    if decision is None or not text:
        raise HTTPException(400, "Please type a question about a branch in the list.")
    explanation = next((e for e in result.explanations if e.branch_id == q.branch), None)
    a = ask.ask(text, decision, explanation, result.season)
    run.chats.append({"branch": q.branch, "question": text, "rule": a.rule, "decision": a.decision, "text": a.text,
                      "label": a.label, "sources": list(dict.fromkeys(s.label() for s, _ in a.passages))})
    return {"rule": a.rule, "decision": a.decision, "text": a.text, "label": a.label,
            "passages": [{"source": source.label(), "text": passage} for source, passage in a.passages]}


class Mark(BaseModel):
    run_id: str
    branch: int
    choice: Literal["cut", "keep"] | None      # None = undo


@app.post("/api/mark")
def mark(m: Mark) -> dict:
    run = find(m.run_id)
    if not any(d.branch_id == m.branch and (d.colour != "green" or d.user_choice) for d in run.result.decisions):
        raise HTTPException(400, "Only a branch in the list can be marked.")
    if m.choice is None:
        run.marks.pop(m.branch, None)
    else:
        run.marks[m.branch] = m.choice
    return redraw(m.run_id, run)


class Height(BaseModel):
    run_id: str
    limit: float | None = Field(None, ge=0, le=1)      # None = no line


@app.post("/api/height")
def height(h: Height) -> dict:
    run = find(h.run_id)
    run.limit = h.limit
    return redraw(h.run_id, run)


def redraw(run_id: str, run: Run) -> dict:
    """Decisions again from the analysed ones: first the height line, then the user's marks."""
    result = run.result
    decisions = [d.model_copy(deep=True) for d in run.base]
    if run.limit is not None:
        rules.limit_height(decisions, result.tree_parts, run.limit * result.photo.height)
    result.explanations = explain.explain_all(decisions, result.tree_parts)
    for d in decisions:
        choice = run.marks.get(d.branch_id)
        if choice and d.colour != "green":             # a mark on a branch no longer listed is dropped
            d.colour, d.user_choice = ("red" if choice == "cut" else "green"), choice
    result.decisions = decisions
    limit_y = None if run.limit is None else run.limit * result.photo.height
    result.plan_image = render.plan_image(result.photo, result.tree_parts, decisions, result.mask.mask, limit_y)
    out = {"run_id": run_id, **view(result)}
    if too_much(result):
        out["messages"] = [*out["messages"], texts.TOO_MUCH_MARKED]
    return out


class Export(BaseModel):
    run_id: str
    done: list[int] = []                                # branches ticked as cut on the page


@app.post("/api/pdf")
def pdf(e: Export) -> Response:
    run = find(e.run_id)
    if run.result.plan_image is None:
        raise HTTPException(400, "There is no plan to save.")
    messages = run.result.messages + ([texts.TOO_MUCH_MARKED] if too_much(run.result) else [])
    try:
        with tempfile.TemporaryDirectory() as folder:
            path = report.build_pdf(run.result.photo, replace(run.result, messages=messages), Path(folder),
                                    run.chats, set(e.done))
            content = path.read_bytes()
    except Exception:
        traceback.print_exc()
        raise HTTPException(500, "The PDF could not be made.") from None
    return Response(content, media_type="application/pdf",
                    headers={"Content-Disposition": 'attachment; filename="pruning-plan.pdf"'})


def too_much(result: main.PlanResult) -> bool:
    """Do the red branches hold more than the yearly share of the crown's wood (length × thickness)?"""
    wood = {b.id: b.length * b.thickness for b in result.tree_parts.branches if b.role not in ("trunk", "leader")}
    cut = sum(wood.get(d.branch_id, 0) for d in result.decisions if d.colour == "red")
    return cut > P.MAX_REMOVAL_SHARE * sum(wood.values())


app.mount("/", StaticFiles(directory=ROOT / "frontend", html=True), name="page")


if __name__ == "__main__":
    print("PruneGuide: open http://localhost:8000")
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="warning")

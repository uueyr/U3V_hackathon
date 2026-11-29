"""PruneGuide web app: serves the page in frontend/ and runs the pipeline on this computer.

    .venv/bin/python server.py          # then open http://localhost:8000

Three requests:
    GET  /api/info      tree types and photo tips
    POST /api/analyse   photo + tree type → main.analyse_photo() → plan picture and branches
    POST /api/ask       a question about one branch → pruneguide/ask.py

Only this computer can reach it (127.0.0.1). One photo is analysed at a time (8 GB of memory).
Errors are caught here and turned into a message for the user (main.py never catches them).
"""
from __future__ import annotations

import base64
import io
import threading
import traceback
import uuid
from collections import OrderedDict
from pathlib import Path

import numpy as np
import uvicorn
from fastapi import FastAPI, Form, HTTPException, UploadFile
from fastapi.staticfiles import StaticFiles
from PIL import Image
from pydantic import BaseModel

import main
from pruneguide import ask, texts, timing
from pruneguide.photo_prep import PhotoError

ROOT = Path(__file__).resolve().parent
MAX_UPLOAD_BYTES = 30 * 1024 * 1024
KEEP_RESULTS = 5                       # recent plans kept in memory, for the questions

app = FastAPI(title="PruneGuide")
results: OrderedDict[str, main.PlanResult] = OrderedDict()
busy = threading.Lock()


@app.get("/api/info")
def info() -> dict:
    return {"trees": timing.tree_types(), "photo_tips": texts.PHOTO_TIPS}


@app.post("/api/analyse")
def analyse(photo: UploadFile, tree: str = Form()) -> dict:
    data = photo.file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(400, "This file is too large. Please upload one photo under 30 MB.")
    if tree not in timing.tree_types():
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
    results[run_id] = result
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
           "photo_image": None, "counts": None, "branches": [], "dead_wood_tip": texts.DEAD_WOOD_TIP}
    if result.mask is not None:                 # also when the photo was refused: it shows why
        out["mask_image"] = as_data_url(mask_picture(result))
        out["photo_image"] = as_data_url(result.photo)
    if result.plan_image is None:
        return out
    out["image"] = as_data_url(result.plan_image)
    out["counts"] = {c: sum(d.colour == c for d in result.decisions) for c in ("red", "yellow", "green")}
    explained = {e.branch_id: e for e in result.explanations}
    shown = sorted((d for d in result.decisions if d.colour != "green"),
                   key=lambda d: (d.colour != "red", d.branch_id))
    for d in shown:
        e = explained[d.branch_id]
        out["branches"].append({
            "number": d.branch_id, "colour": d.colour, "label": texts.COLOUR_LABEL[d.colour],
            "rule": texts.RULE_NAMES[d.rule_id], "why": e.why, "check": e.check, "if_yes": e.if_yes,
            "if_no": e.if_no, "how": e.how, "sources": list(dict.fromkeys(s.label() for s in e.sources))})
    return out


class Question(BaseModel):
    run_id: str
    branch: int
    question: str


@app.post("/api/ask")
def answer(q: Question) -> dict:
    result = results.get(q.run_id)
    if result is None or result.decisions is None:
        raise HTTPException(404, "This plan is no longer available. Please analyse the photo again.")
    decision = next((d for d in result.decisions if d.branch_id == q.branch), None)
    text = q.question.strip()[:300]
    if decision is None or not text:
        raise HTTPException(400, "Please type a question about a branch in the list.")
    explanation = next((e for e in result.explanations if e.branch_id == q.branch), None)
    a = ask.ask(text, decision, explanation, result.season)
    return {"rule": a.rule, "decision": a.decision, "text": a.text, "label": a.label,
            "passages": [{"source": source.label(), "text": passage} for source, passage in a.passages]}


app.mount("/", StaticFiles(directory=ROOT / "frontend", html=True), name="page")


if __name__ == "__main__":
    print("PruneGuide: open http://localhost:8000")
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="warning")

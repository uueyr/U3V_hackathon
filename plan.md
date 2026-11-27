# PruneGuide — Build Plan (first steps)

Scope: **apple tree, winter (dormant) pruning of a mature tree.** Branches are identified **manually**: the user draws lines on the photo, and everything downstream works from those lines. No VLM or segmentation in the first version.

## The core idea in one line

Photo → user draws trunk + branches → Python rules color each branch → LLM + RAG explains each decision with a citation → user prunes → "after" photo → checklist.

---

## 0. Setup (first hour, everyone)

1. `git init`, add `.gitignore` (`.venv/`, `__pycache__/`, `data/index/`, `logs/`, `.env`).
2. Python 3.11 venv, then install:
   ```
   streamlit streamlit-drawable-canvas pydantic>=2 pillow opencv-python-headless
   pypdf sentence-transformers faiss-cpu ollama pytest
   ```
3. Ollama: `ollama pull qwen2.5:7b` (or `llama3.1:8b`), check that it answers within a few seconds on your laptop.
4. **Risk check, do this first:** confirm `streamlit-drawable-canvas` displays a background image on your Streamlit version. Newer Streamlit releases broke it. If the image doesn't show up, pin an older `streamlit` in `requirements.txt` or patch it, and settle this before anyone builds UI on top.

### Repo layout

```
app.py                  # Streamlit UI
pruneguide/
  models.py             # Pydantic contracts
  annotate.py           # canvas output → list[Branch]
  geometry.py           # angles, intersections, lengths, "inward" test
  rules.py              # Rule Engine (no LLM)
  render.py             # draw colored lines + cut marks on the photo
  rag/
    ingest.py           # PDFs → chunks → FAISS index
    retrieve.py
  explain.py            # LLM explanations with sources
  verify.py             # before/after comparison → VerificationReport
data/
  sources/              # downloaded guides (PDF/HTML)
  chunks.jsonl          # hand-checked chunks with metadata
  photos/               # test photos + reference annotations (JSON)
tests/
logs/
```

---

## 1. Manual branch identification (the foundation)

### What the user draws

1. **Trunk first:** one line from the ground up to where the main scaffold branches split. This becomes the tree's central axis.
2. **Branches:** one straight line per branch, **always drawn from the base to the tip.** The direction matters, because the rules need to know where a branch starts.
3. **Optional tags per branch** (selected in a list after drawing): `dead`, `broken`, `diseased`. These can't be inferred from a line, so the user supplies them.

Keep to straight segments for v1. A curved branch can be drawn as two segments.

### Data contract (extends the one in the spec)

```python
class Branch(BaseModel):
    id: int
    start_xy: tuple[int, int]      # base, pixels
    end_xy: tuple[int, int]        # tip
    angle_deg: float               # 0 = straight up, 90 = horizontal
    length_px: float
    parent_id: int | None = None   # branch (or trunk = 0) it grows from
    tags: set[Literal["dead", "broken", "diseased"]] = set()
```

### `annotate.py` tasks

- Convert canvas `json_data["objects"]` (line objects) into `Branch`. Watch out: the canvas stores lines as `left/top` plus `x1,y1,x2,y2` offsets, so compute absolute coordinates and check them by drawing them back.
- Scale coordinates if the canvas is shown smaller than the original photo.
- `parent_id` = the trunk or branch whose segment lies closest to this branch's `start_xy`.
- Save/load annotations as JSON in `data/photos/<name>.branches.json`. This gives you reusable test fixtures and lets the demo skip drawing if time is short.

**Milestone 1 (end of morning, day 1):** upload photo → draw → see the list of branches with angles → save JSON.

---

## 2. Rule Engine (plain Python, deterministic)

Each rule is a function `(branch, all_branches, trunk) -> BranchDecision | None`. Rules run in priority order, and the first match wins. Every rule has an ID that matches a chunk in the RAG corpus.

| ID | Rule | Geometry test (starting values, tune on test photos) | Color |
|---|---|---|---|
| R01_dead_damaged | Dead, broken, diseased | tag present | red |
| R02_water_sprout | Vertical shoot growing from a scaffold branch | `angle_deg < 20` and `parent_id != 0` | red |
| R03_inward | Grows toward the center of the crown | tip is closer to the trunk axis than the base is, and it's not a scaffold | red |
| R04_crossing | Two branches cross or rub | segments intersect → the shorter/thinner one is red, the other stays | red |
| R05_narrow_crotch | Narrow angle to the trunk | angle between branch and trunk `< 30°` (verify against the guides) | yellow |
| R06_max_removal | Don't remove too much in one season | if red length / total length > threshold, downgrade the lowest-priority reds to yellow | yellow |
| — | Nothing matched | — | green |

- **Removal threshold for R06:** take the exact number from the corpus and cite it. Don't hardcode a guess.
- **Cut point** for red branches: a point on the branch line a few pixels out from `start_xy` (just outside the branch collar). Render it as a short perpendicular tick.
- **Unit tests first** (`tests/test_rules.py`), using synthetic branches: a vertical shoot is red, an inward branch is red, crossing branches give exactly one red, too many reds trigger downgrades to yellow.

**Milestone 2 (end of day 1):** saved annotation → colored overlay on the photo with cut marks, with all rule tests passing. **This is already a working demo without any LLM.**

---

## 3. RAG corpus (can run in parallel from hour 1)

1. Download the 4 core guides into `data/sources/` (Penn State, UMass, Utah State, UNH; the NC State one is optional).
2. Extract text with `pypdf`, then **chunk by meaning by hand:** one chunk = one rule or subsection. With 4 short documents this takes about an hour and is more reliable than automatic splitting.
3. `data/chunks.jsonl`, one line per chunk:
   ```json
   {"id": "umass_03", "source": "UMass — Apple Tree Pruning: A Few Basic Rules", "page": 1, "rule_id": "R02_water_sprout", "text": "..."}
   ```
4. Every rule ID R01–R06 must have at least one chunk. Rules shown in diagrams (cut position, collar) need a hand-written text version.
5. Embed with `sentence-transformers` (`BAAI/bge-small-en-v1.5` is fast; `bge-m3` if you have time) and store in FAISS under `data/index/`.
6. Retrieval: filter by `rule_id` first, then fall back to semantic search. This makes citations near-deterministic.
7. Test: 5–10 questions ("what do I do with water sprouts?") and check the right source is in the top 3.

---

## 4. Explainer (day 2 morning)

- Input: `BranchDecision` + retrieved chunks. Output: `Explanation` (Pydantic), using Ollama's `format=` JSON-schema output.
- Prompt: "Explain to a non-gardener in 1–2 sentences why this branch is {color}. Use only the provided excerpts. Cite the source and page." For yellow branches, also return `pros` / `cons`.
- Sources come from chunk metadata, **not from the LLM**. Attach them in code so the model can't invent citations.
- Cache explanations per `(rule_id, color)` so the demo isn't waiting on the LLM.

## 5. UI flow (Streamlit)

1. **Upload & annotate:** photo, canvas, trunk/branch mode toggle, tag selector, "Load saved annotation" button.
2. **Plan:** colored overlay; clicking a branch in the side list shows its explanation and source. Yellow branches get **Cut / Keep** buttons, and the decision updates the plan.
3. **Verify:** upload the "after" photo (shown with the "before" lines overlaid for alignment). The user redraws the remaining branches, `verify.py` matches them to the originals by endpoint distance, and the checklist is shown: all reds removed? no greens removed? removed share under the threshold?

The "after" photo for the demo can be simulated (branches painted out on a copy). Tell the judges that, since apples are pruned in late winter.

## 6. Logging

Each run writes `logs/<timestamp>.json` with the photo name, branches, decisions, retrieved chunk IDs, explanations and timings. That costs about 20 lines of code and gives you numbers for the presentation.

---

## Suggested split (adjust to team size)

| Person | Day 1 | Day 2 |
|---|---|---|
| A | Setup, canvas → `Branch`, save/load JSON | Verify screen + matching |
| B | `geometry.py` + `rules.py` + tests | Render polish, R06 tuning on real photos |
| C | Corpus download, manual chunking, FAISS | Explainer + caching |
| D | Collect 5–10 photos, make reference annotations | Pitch, demo video, agreement numbers |

## Checkpoints

- [ ] **D1 midday:** draw branches on a photo and save JSON
- [ ] **D1 evening:** colored plan with cut marks, rule tests green, corpus indexed
- [ ] **D2 midday:** explanations with real citations in the UI
- [ ] **D2 afternoon:** verify flow end-to-end, agreement score vs reference on 2–3 photos
- [ ] **D2 end:** README (architecture + run steps), recorded backup demo video

## Not doing in v1

Automatic branch detection (VLM/SAM), other fruit species, summer pruning, curved branch tracing, Langfuse. VLM detection is a possible stretch goal once everything above works, and it can plug in as an alternative producer of `list[Branch]`.

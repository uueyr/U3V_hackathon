# PruneGuide: Architecture

How PruneGuide is built: the parts, what each one does, and how data moves between them.
For installing and using it, see the [README](../README.md).

**The idea in one line: AI sees the tree, code measures it, written rules decide, and a language model only answers questions.**

## Contents

- [High-Level Architecture](#high-level-architecture)
- [AI Architecture: Models and RAG](#ai-architecture-models-and-rag)
- [Script Architecture: Measuring and Rules](#script-architecture-measuring-and-rules)
- [The pipeline step by step](#the-pipeline-step-by-step)
- [The web app](#the-web-app)
- [Data](#data)
- [Repository structure](#repository-structure)
- [Tests](#tests)
- [Design decisions](#design-decisions)
- [Known limits](#known-limits)

---

## High-Level Architecture

![High-level architecture](diagrams/1-high-level.png)

| Part | What happens | What does the work | Can it change the plan? |
|---|---|---|---|
| **1 · AI** | Finds the tree, its trunk and branches in the photo | SegFormer, Qwen2.5-VL, SAM 2 | It decides what the script gets to see |
| **2 · Script** | Measures branches and decides cut, check or keep, with a reason and a guide page | Plain Python and fixed texts | **Yes: the colours come from here** |
| **3 · Verification** | The user cuts, ticks off each cut branch, and asks about anything unclear | The checklist; a language model answering from guide passages | The user can mark a branch red or green. The language model cannot |

*Verification* means the user checks off their own work. The app does not check the tree from a second photo.

---

## AI Architecture: Models and RAG

Bright boxes are AI models. The script part is one dashed block.

### From photo to tree mask

![AI: from photo to plan](diagrams/2-ai-photo-to-plan.png)

SegFormer's rough shape gives exact points on the trunk; Qwen says which shape is yours; SAM 2 outlines the object under those points; code then removes the sky between the branches. Qwen also labels the photo bare, partly leafy, leafy or in bloom, and leafy or blooming trees stop before the outline.

### Asking about a branch (RAG)

![AI: asking about a branch](diagrams/3-ai-rag.png)

RAG means: first search the guides, then let the language model answer from what was found.

| Step | What | Where |
|---|---|---|
| Index | All guide passages become vectors, once per run | `ask._index` |
| Retrieve | The 3 passages closest to the question, plus the branch's own rule passages | `ask.retrieve` |
| Answer | `qwen2.5:3b` writes from those passages and fixed facts | `ask._generate` |
| Frame | Code adds the rule, decision, sources and the "can be wrong" label | `ask.ask` |

- Questions about **when** to cut never reach the model; the pruning calendar answers them.
- An answer that says the guides don't cover it, or sends the user elsewhere, is replaced by a fixed sentence.
- Without Ollama, the passages are shown without an answer.
- **Nothing checks that the model's sentences agree with the guides**, so an answer can be wrong.

### The models

All pre-trained; we trained none.

| Model | Job | Gets | Gives | Runs with | Size |
|---|---|---|---|---|---|
| SegFormer-B2 (`nvidia/segformer-b2-finetuned-ade-512-512`) | Rough tree shapes | Photo | Tree-like pixels | PyTorch | 0.22 GB |
| Qwen2.5-VL 3B (`qwen2.5vl:3b`) | Which tree, leaves | Photo and a written question | A trunk point and a label | Ollama | 3.2 GB |
| SAM 2.1 small (`facebook/sam2.1-hiera-small`) | Exact outline | Photo and 3 trunk points | The tree's area | PyTorch | 0.18 GB |
| `nomic-embed-text` | Search by meaning | Question and passages | Vectors | Ollama | 0.27 GB |
| `qwen2.5:3b` | Writes answers | Facts, passages, question | Up to 3 sentences | Ollama | 1.9 GB |

### How the models and the rules talk to each other

| Direction | What passes | What cannot happen |
|---|---|---|
| Vision models → script | Only the tree mask | The rules never look at the photo |
| Script → language model | The decision, rule and explanation, as fixed facts | The model is not asked to decide |
| Language model → script | **Nothing** | It cannot change a colour: there is no path back |

---

## Script Architecture: Measuring and Rules

Plain Python, no AI. Light boxes are settings and data going in.

### The whole flow

![Script: the whole flow](diagrams/4-script-flow.png)

### How the branches are built (`measure.py`)

![Script: how branches are built](diagrams/5-script-branches.png)

The result is `TreeParts`: every branch with its role, parent, length (share of tree height), thickness (share of the trunk), angle from vertical, fork angle and a confidence. Pixel positions are used only for drawing.

### How one branch is decided (`rules.py`)

![Script: how one branch is decided](diagrams/6-script-decision.png)

| Rule | When | Result |
|---|---|---|
| Carries a thick branch on | Leaves a leader or main limb near its end, same direction | 🟢 |
| 6 · Competing with the main stem | Apple, pear, quince: thin, clearly traced, almost upright, off the trunk or leader, below the leader's tip | 🔴 |
| 1 · Straight-up shoot | Side branch near vertical on a limb or leader, not at its end | 🔴, or 🟡 if big, doubtful or a forked tip |
| 2 · Hanging | Points well below horizontal | 🔴, or 🟡 if big or doubtful |
| 3 · Crossing | The thinner of two branches that cross in the photo | 🟡 |
| 4 · Growing inward | Tip much closer to the trunk than the base | 🟡 |
| 5 · Tight V | Narrow fork, also narrow a little away from the joint | 🟡 |
| 7 · Bunch of shoots | Most shoots clearly point up, down or inward | 🟡, otherwise 🟢 |
| 8 · Too high | Above the height line the user set | 🟡 |
| Safety limits | At most 5 red, one third of the wood, 3 large cuts | Extra reds become 🟡 "cut next year" |

Only a few numbers come from the guides (45° fork, one third, 3 large cuts); the rest were tuned or agreed by the team. All of them are in [`backend/parameters.py`](../backend/parameters.py).

**Red paint** (`thin_growth.py`): wood in the mask with no branch line of its own is painted red, after thick branches have been followed on to where the mask continues. This is the **team's own rule, not from the guides**, so the app shows a note with it. Switch: `PAINT_UNMARKED_RED`.

**Not checked:** wood with no colour was not judged.

---

## The pipeline step by step

`main.py` runs these in order, one direct call each. Errors are not caught there, so a failure points at the file and line.

| # | File | In → out | May stop with |
|---|---|---|---|
| 1 | `timing.py` | tree type, date → season result | unknown tree type |
| 2 | `photo_prep.py` | photo → upright RGB image without metadata | unreadable or too small photo |
| 3 | `tree_locator.py` | image → which tree, trunk points, foliage | |
| 4 | `leaf_check.py` | foliage → go or stop | no tree · leafy · in bloom |
| 5 | `tree_outline.py` | image, points → tree mask | |
| 6 | `measure.py` | mask → `TreeParts` | |
| 7 | `photo_check.py` | `TreeParts` → go or stop | busy background · retake |
| 8 | `rules.py` | `TreeParts` → one decision per branch | |
| 9 | `explain.py` | decisions → why, check, how, sources | |
| 10 | `render.py` | decisions, mask → plan picture (uses `thin_growth.py`) | |
| 11 | `report.py` | plan → PDF (only with `--pdf`) | |

`ask.py` and `report.py` are also called by the web app after the plan exists.

---

## The web app

`server.py` (FastAPI) serves the page in `frontend/` and calls the pipeline. It listens only on this computer, analyses one photo at a time, and keeps the last 5 plans in memory.

| Request | Does |
|---|---|
| `GET /api/info` | Tree types and photo tips |
| `GET /api/examples`, `GET /api/examples/<name>` | The photos in `examples/` |
| `POST /api/analyse` | Photo and tree type → `main.analyse_photo()` → pictures and branches |
| `POST /api/ask` | A question about one branch → `ask.py` |
| `POST /api/mark` | Mark a branch red or green, or undo; the plan is redrawn |
| `POST /api/height` | Set or remove the height line; the plan is redrawn |
| `POST /api/pdf` | The plan as it is now, with questions and ticked cuts, as a PDF |

Marks and the height line are applied again to the original decisions each time, so undoing is exact. Nothing is stored after the server stops. The web app writes no files (the PDF is built in a temporary folder).

---

## Data

| File | Holds | Used by |
|---|---|---|
| `data/knowledge.csv` | 81 guide passages: id, topic, source, link, page, text | `explain.py`, `ask.py`, `report.py` |
| `data/fruit_trees_types.csv` | Good pruning times per tree type, with source and page | `timing.py` |

The passages were extracted from five university guides and checked against their pages. The extraction scripts are no longer in the repository (they are in the Git history). Which passages support which rule is listed in `texts.RULE_SOURCES`.

---

## Repository structure

```
.
├── main.py                 the pipeline, also a command-line tool
├── server.py               the web app
├── requirements.txt        exact package versions
├── pytest.ini
├── backend/
│   ├── parameters.py       every number and model name
│   ├── texts.py            every sentence the user sees, rule names and their sources
│   ├── models.py           the data passed between steps
│   ├── timing.py           season check
│   ├── photo_prep.py       open, rotate, check and resize the photo
│   ├── tree_locator.py     SegFormer + Qwen2.5-VL
│   ├── leaf_check.py       leaves or blossom → stop
│   ├── tree_outline.py     SAM 2 + removing the sky
│   ├── measure.py          mask → branches
│   ├── photo_check.py      good enough for a plan?
│   ├── rules.py            the pruning rules and safety limits
│   ├── thin_growth.py      follow thick branches on; red paint
│   ├── explain.py          explanations and sources
│   ├── render.py           draws the plan
│   ├── ask.py              guide search and answers (RAG)
│   └── report.py           the PDF
├── frontend/               index.html · app.js · style.css
├── data/                   knowledge.csv · fruit_trees_types.csv
├── examples/               your own photos for the Examples button (not in the repository)
├── research/               study of the economic effect for Austria (PDF)
├── tests/                  one test file per part, plus conftest.py
└── docs/
    ├── architecture.md     this file
    ├── diagrams/           the pictures above and their Mermaid sources (.mmd)
    └── images/             screenshot for the README
```

Rules of the code: numbers only in `parameters.py`, user-facing sentences only in `texts.py` (the web page has its own fixed labels), decisions only in `backend/`, never in `server.py` or the page.

To change a diagram, edit its `.mmd` file and export it as a PNG with the same name (for example with <https://mermaid.live>).

---

## Tests

`pytest` runs 175 tests in about a minute (161 on a fresh download: 14 need a photo in `examples/`).

| Test file | Covers |
|---|---|
| `test_photo_prep.py`, `test_timing.py`, `test_leaf_check.py`, `test_photo_check.py` | The checks and their messages |
| `test_tree_locator.py`, `test_tree_outline.py` | Finding and outlining the tree (SegFormer and SAM 2 run for real) |
| `test_measure.py` | Building branches from drawn and real masks |
| `test_rules.py` | Every rule and safety limit, on a hand-made tree |
| `test_explain.py`, `test_texts.py`, `test_data.py` | Explanations, sources, wording, data files |
| `test_render.py`, `test_thin_growth.py`, `test_report.py` | The picture, red paint and PDF |
| `test_ask.py` | Search and answers, with stand-ins for Ollama |
| `test_main.py` | The whole pipeline on a photo from `examples/` |
| `test_server.py` | Every web request, bad input, and that the page matches its script |
| `test_parameters.py` | Settings stay within sensible limits |

Tests that need a real photo are skipped if `examples/` is missing or empty. No test needs Ollama.

---

## Design decisions

| Decision | Why |
|---|---|
| Rules decide, not a model | The same measurements give the same colours, and every colour has a reason and source |
| Sizes relative to the tree | Photo size and distance don't matter |
| A big or doubtfully traced branch is never red | A wrong cut can't be undone; a missed one can wait a year |
| Every yellow has a check and an action for both answers | The user can finish without asking anyone else |
| Explanations are fixed texts | They can't invent reasons or turn "check" into "cut" |
| The language model only answers questions, labelled | It can be wrong |

---

## Known limits

- One flat photo: no depth, so crossing and inward growth are never red.
- Thin or hidden wood is missed; dense crowns give crowded plans.
- The tree mask starts from random values, so the same photo can give slightly different plans.
- The season check compares whole seasons, not months (December counts as good for apple, although the Nebraska guide says not before January). Northern hemisphere only.
- No measured accuracy; no gardener has checked the decisions.
- SegFormer's weights are, as far as we know, for non-commercial use.

# PruneGuide

**A pruning assistant for fruit trees: take a photo, get a plan of which branches to cut, which to check and why.**

Team U3V · Challenge 02 *"The $15-an-Hour Expert"* · Universität Klagenfurt Hackathon 2026

---

## What it does

1. The user picks the **tree type** and uploads a **photo of the bare tree**.
2. **AI finds the tree** in the photo; code measures every branch (length, thickness, angles).
3. **Rules from university pruning guides** colour each branch:
   🔴 **Cut** · 🟡 **Be careful** (with a check at the tree and what to do) · 🟢 **Keep**
4. Every decision comes with a plain-language **explanation and its source** (guide name and page).
5. *Planned:* save the plan as a **PDF**, and check an "after" photo against it.

The tool also warns when it is the wrong season to cut, and asks for a better photo when the tree still has leaves or the background is too busy.

> **AI sees the tree, rules from the guides decide, every decision names its source.**

## Status

| Part | Status |
|---|---|
| Architecture and design | ✅ [`docs/architecture_high_level.md`](docs/architecture_high_level.md) |
| Knowledge base: 81 guide passages, pruning seasons for 7 tree types | ✅ [`data/`](data/) |
| Pipeline skeleton (`main.py`, one file per step) | ✅ |
| Season check, tree detection (SegFormer + Qwen2.5-VL + SAM 2), leaf check, branch measuring, photo quality check | ✅ |
| Rules, explanations (fixed texts), plan picture | ✅ not yet checked by a gardener |
| PDF, result check | 🔧 planned |
| Web app: upload a photo, see the plan, ask about a branch (`server.py`) | ✅ |

## Quick start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
brew install ollama && ollama serve &   # local AI server
ollama pull qwen2.5vl:3b                 # photo verdict model (~3.2 GB)
ollama pull qwen2.5:3b                   # answers questions about a branch (~1.9 GB)
ollama pull nomic-embed-text             # searches the guides (~0.3 GB)

# the web app: then open http://localhost:8000
python server.py

# run the pipeline on one photo, step by step
python main.py path/to/tree.jpg --tree apple
python main.py path/to/tree.jpg --tree apple --date 2026-02-15   # pretend another date
```

Steps that are not built yet stop the run with a message pointing at their file.

```bash
pytest          # run all tests
```

Tests for steps that are not built yet are marked as expected failures (`x`); they describe what each step must do and turn green by themselves once it is built.

## Repository

```
main.py                 the pipeline: runs each step in order and logs what happens where
pruneguide/             all app logic, one file per step
  parameters.py         every number, for quick tuning (relative values only)
  models.py             the data passed between steps (TreeParts, BranchDecision, …)
  texts.py              every fixed text the user sees
  timing.py … verify.py the pipeline steps
data/
  knowledge.csv         guide passages with source and page
  fruit_trees_types.csv tree types and their pruning seasons
scripts/knowledge_base/ builds knowledge.csv from the guide PDFs
tests/                  one test file per step; tests for unbuilt steps double as their spec
docs/
  architecture_high_level.md   how everything works and why
  adding_sources.md            how to add a new guide to the knowledge base
```

## Sources

The knowledge base is built from five university extension guides: PNW Extension (PNW 400, 2025), Nebraska Extension (EC1233, 2018), Utah State University (HG 363, 1994), Penn State Extension (Open Center) and Ohio State University (Bulletin 313, 1962). Every passage in [`data/knowledge.csv`](data/knowledge.csv) keeps its source, link and page number.

## Team

U3V · members: TBD

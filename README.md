# PruneGuide

**Take a photo of your bare fruit tree and get a pruning plan: which branches to cut, which to check, which to keep, and why.**

Team **U3V** · Universität Klagenfurt Hackathon 2026 · Challenge 02, *"The $15-an-Hour Expert"*

**Team members:** Maksym Uriadov · Denys Uriadov · Vladyslav Uhrik · Danylo Vovk

![PruneGuide showing a pruning plan](docs/images/web-plan.png)

*A finished plan on the web page. The tree photo in this screenshot is AI-generated.*

---

## Contents

- [What PruneGuide is](#what-pruneguide-is)
- [What you need](#what-you-need)
- [Install, step by step](#install-step-by-step)
- [Start the website](#start-the-website)
- [Use the website](#use-the-website)
- [Take a good photo](#take-a-good-photo)
- [Use it from the command line](#use-it-from-the-command-line)
- [Run the tests](#run-the-tests)
- [If something goes wrong](#if-something-goes-wrong)
- [What it cannot do](#what-it-cannot-do)
- [Project layout](#project-layout)
- [Sources](#sources)

---

## What PruneGuide is

Pruning a fruit tree well takes experience: which shoots to remove, how much, when, and how to make the cut. A beginner has to read several guides and still doesn't know how the advice applies to *their* tree. PruneGuide applies the advice to the tree in your photo.

**You** choose the tree type and add one photo of the tree without leaves. **PruneGuide** then:

1. **Finds your tree** in the photo and outlines its trunk and branches (AI models).
2. **Measures every branch** it can trace: length, thickness, angle, and what it grows from (plain code).
3. **Decides** for each branch using pruning rules written from five university extension guides (plain code).
4. **Shows the plan on your photo:**

| Colour | Meaning |
|---|---|
| 🔴 Red line | **Cut** this branch. You get instructions for the cut. |
| 🟡 Yellow line | **Be careful.** Check one thing at the tree; the answer tells you whether to cut. |
| 🟢 Green line | **Keep.** |
| Red paint | Thin growth that doesn't carry a main branch on (our team's own rule, see below). |
| No colour | **Not checked.** The app did not judge this wood. |

5. **Helps you do the job:** every marked branch says why and cites its guide page; you can ask questions about it, tick off what you have cut, change the plan, and save everything as a PDF.

**Who decides what.** The AI models find the tree; they don't decide what to cut. The colours come from written rules, so the same measurements always give the same result. The language model that answers your questions cannot change the plan.

**The red paint** marks thin wood inside the crown that has no branch line of its own. This is a decision of our team, not a rule from the guides, so the app shows a note with it: keep short stubby shoots (they carry fruit) and never remove more than one third of the tree in a year.

**Please note:** the advice has not been checked by a gardener, and we have not measured how accurate it is. Treat it as help, not as an expert's verdict.

---

## What you need

| | |
|---|---|
| Computer | Tested only on **macOS with Apple Silicon** (M1, 8 GB memory). Linux and Windows are untested. |
| Free disk space | About **8 GB** (AI models about 6 GB, Python packages about 1.2 GB) |
| Internet | For installing and for the first run (model downloads) |
| Software | Git, Python **3.13**, [Ollama](https://ollama.com) |

The AI models:

| Model | What it does | Size | How you get it |
|---|---|---|---|
| `qwen2.5vl:3b` | Says which tree is yours and whether it has leaves | 3.2 GB | `ollama pull` |
| `qwen2.5:3b` | Writes answers to your questions | 1.9 GB | `ollama pull` |
| `nomic-embed-text` | Searches the guides for your question | 0.27 GB | `ollama pull` |
| SegFormer-B2 | Finds tree-like areas | 0.22 GB | downloads itself on the first run |
| SAM 2.1 small | Outlines your tree | 0.18 GB | downloads itself on the first run |

---

## Install, step by step

All commands go into the **Terminal** app (macOS: press `Cmd`+`Space`, type *Terminal*, press `Enter`).

### 1. Install the tools (once)

If you don't have [Homebrew](https://brew.sh), install it first. Then:

```bash
brew install git python@3.13 ollama
```

### 2. Get the project from GitHub

The project page is **<https://github.com/uueyr/U3V_hackathon>** (the `main` branch).

```bash
git clone https://github.com/uueyr/U3V_hackathon.git
cd U3V_hackathon
```

Without Git: on the project page press **Code → Download ZIP**, unpack it, and `cd` into the folder.

### 3. Install the Python packages

```bash
python3.13 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

The second line "activates" the project's own Python. Do it again in every new Terminal window.

### 4. Start Ollama and download its models

```bash
brew services start ollama          # runs Ollama in the background
ollama pull qwen2.5vl:3b
ollama pull qwen2.5:3b
ollama pull nomic-embed-text
```

Check with `ollama list`: all three should appear.

---

## Start the website

In the project folder:

```bash
source .venv/bin/activate
python server.py
```

The Terminal prints:

```
PruneGuide: open http://localhost:8000
```

Open **<http://localhost:8000>** in your browser. Leave the Terminal window open; press `Ctrl`+`C` there to stop.

The address works only on the computer that runs the app.

---

## Use the website

### Example photos

Example photos are **not part of the repository**. To get a one-click demo:

1. Create a folder named `examples` in the project folder.
2. Put a few bare-tree photos into it (`.jpg`, `.png`, `.webp`, `.heic`).
3. Reload the page: an **Examples** button appears.
4. Press it and click a picture. It loads, selects a tree type (apple) and makes the plan by itself.

### Use your own photo

1. **Tree type:** apple, apricot, cherry, peach, pear, plum, quince, or **Not sure / other** (you get a plan but no cutting dates).
2. **Choose photo**, or drag the photo onto the box.
3. **Make my plan.** On our test computer this takes about 20–40 seconds; the very first run takes longer because models download.

### Read the result

- **Banners** at the top: for example *"Don't cut now!"* with the best months, or *"The tree touches the edge of the photo"*.
- **Plan · Mask · Photo** buttons switch the picture. **Mask** shows in pink what the app recognised as your tree. If much of your tree is not pink, take a better photo.
- **Branch list:** open a branch to see why it is marked, what to check, how to cut, the rule, and the guide pages. The number matches the number on the picture.

### Work with the plan

| You want to | Do this |
|---|---|
| Decide a yellow branch | Do the check at the tree, then press **Mark as red (cut)** or **Mark as green (keep)** |
| Overrule a red branch | **Mark as green (keep)** |
| Go back | **Undo my choice** |
| Track your work | Tick **Done** next to each branch you have cut |
| Keep the tree from growing too tall | **Set a height limit**, then drag the blue line. Branches above it turn yellow: cut back to a side branch below the line, over 2–3 years |
| Ask something | Type into **Ask about this branch** and press **Ask** |
| Keep a copy | **Download PDF** |

If the branches you marked red add up to more than one third of the tree, a warning appears.

### Asking questions

Type for example *"Why should I cut this?"* or *"Should I paint the cut?"*. The app searches the guide passages and a language model writes a short answer. Each answer shows the branch's rule, the passages used, and the note **"AI answer, can be wrong"**. Questions about **when** to cut are answered from the pruning calendar instead, without the language model.

The first answer can take about 25 seconds while the model loads.

### The PDF

It contains: when to cut (if you chose a tree type), the plan picture, your photo and the mask, every marked branch (who marked it, whether it is done, check, how to cut, sources), notes, and your questions with their answers.

Ticks, marks and questions are not saved when you reload the page: download the PDF first.

---

## Take a good photo

- Take it when the tree has **no leaves**.
- Get the **whole tree**, including the bottom of the trunk, with a little space around it.
- Stand 5–10 m away and hold the camera level.
- Put **sky or a plain wall** behind the tree, not another tree.
- Use the **original** photo, not one sent through a messenger (it loses thin branches).

Young, open trees give the best plans. Large, dense crowns give crowded, less useful ones.

The app stops with a message if it finds no tree, the tree is in leaf or in bloom, the background is too busy, the tree is too small in the picture, or the photo is under 600 pixels on its longer side.

---

## Use it from the command line

The same pipeline without the website:

```bash
python main.py path/to/your-tree.jpg --tree apple --date 2026-02-15 --pdf
```

Replace `path/to/your-tree.jpg` with any bare-tree photo.

| Option | Meaning |
|---|---|
| `--tree` | `apple`, `apricot`, `cherry`, `peach`, `pear`, `plum`, `quince` or `unspecified` (required) |
| `--date` | Pretend today is this date (`YYYY-MM-DD`), to see the season warning change |
| `--pdf` | Also make the PDF |
| `--out` | Folder for the results (default: `output/<date-time>/`) |

Example output:

```
PruneGuide · apple · 2026-02-15
  [ 1] Season check           timing.py        0.00s  winter: right season
  [ 2] Prepare photo          photo_prep.py    0.03s  1086×1448 PNG (kept size)
  [ 3] Locate tree (AI)       tree_locator.py 31.27s  qwen+segformer · foliage bare · trunk [(544, 1296)] · Qwen 27s
  [ 4] Leaf check             leaf_check.py    0.00s  bare
  [ 5] Outline tree (AI)      tree_outline.py  4.40s  tree 4% of photo · kept 28% of SAM's area · issues ['touches_edge']
  [ 6] Detect branches        measure.py       0.15s  11 parts · clutter 0.00
  [ 7] Clutter + quality      photo_check.py   0.00s  ok
  [ 8] Colour branches        rules.py         0.00s  🔴 1 · 🟡 0 · 🟢 10
  [ 9] Explanations           explain.py       0.00s  1 with sources
  [10] Draw plan              render.py        0.18s  plan.png
  [11] Build PDF              report.py        0.12s  pruning-plan.pdf

Result: plan
```

The results folder holds `plan.png`, `mask.png`, `tree_parts.json`, `decisions.json`, `explanations.json` and, with `--pdf`, `pruning-plan.pdf`.

---

## Run the tests

```bash
source .venv/bin/activate
pytest
```

On a fresh download: **161 tests pass and 14 are skipped**. The 14 need a real tree photo; put one into `examples/` and all 175 run (about a minute, using SegFormer and SAM 2). Ollama is not needed: the tests stand in for it.

---

## If something goes wrong

| What you see | What to do |
|---|---|
| `address already in use` | The app is already running: just open the address. To stop the old one: `lsof -ti:8000 \| xargs kill` |
| The page says the app is not running | Start it again with `python server.py` |
| `command not found: python3.13` | `brew install python@3.13` |
| `ModuleNotFoundError` | Activate the environment: `source .venv/bin/activate` |
| Banner *"We couldn't check the photo for leaves"* | Ollama is not running: `brew services start ollama` |
| *"The AI answer isn't available right now"* | Start Ollama and check `ollama list` for all three models |
| *"This photo is too small"* | Upload the original photo, not a screenshot or thumbnail |
| *"Please take the photo again…"* | Follow the reason given and the photo tips |
| Very slow | Close other programs; the models need most of 8 GB of memory |
| The same photo gives a slightly different plan | Known: the outline step starts from random values |

---

## What it cannot do

- It judges **one flat photo**: it can't see depth, so crossing or inward branches are only ever "be careful".
- Thin twigs are often missed. Wood without colour was **not checked**.
- Dense crowns, busy backgrounds and neighbouring trees can mislead it.
- It cannot see dead or diseased wood; the app reminds you to check.
- The season check uses your computer's date, assumes the **northern hemisphere**, and compares whole seasons, not exact months. For example, it treats December as a good time for apple, although the Nebraska guide says not to prune before January. **Check the months shown.**
- It does not check your work from a second photo; you tick off the cuts yourself.
- The advice is not checked by a gardener and its accuracy is not measured.

---

## Project layout

```
main.py        the pipeline: one step per file, in order
server.py      the web app
backend/       all the logic
frontend/      the web page (HTML, CSS, JavaScript)
data/          guide passages and pruning seasons
examples/      your own photos for the Examples button (not in the repository)
tests/         automated tests
docs/          architecture and diagrams
research/      study of the economic effect for Austria (PDF)
```

How it works inside, with diagrams: **[docs/architecture.md](docs/architecture.md)**.

---

## Sources

81 passages with page numbers, in [`data/knowledge.csv`](data/knowledge.csv), from:

- Nebraska Extension: *Pruning Fruit Trees* (EC1233, 2018)
- PNW Extension: *Training and Pruning Your Home Orchard* (PNW 400)
- Utah State University Extension: *Pruning the Orchard* (HG 363, 1994)
- Penn State Extension: *Pruning and Training Home Fruit Trees to an Open Center*
- Ohio State University Extension: *Pruning Fruit Trees* (Bulletin 313, 1962)

All AI models are pre-trained; we trained none of them. As far as we know, NVIDIA's SegFormer weights are for non-commercial use.

---

## Team U3V

Maksym Uriadov · Denys Uriadov · Vladyslav Uhrik · Danylo Vovk

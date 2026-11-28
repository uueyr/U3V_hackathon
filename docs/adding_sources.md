# How to Build the Knowledge Files

Step-by-step instructions for turning pruning guides into the two data files the app uses. Each step says **what to run, what it does, what comes out, and what to check**. Written so a team member **or an AI agent** can follow it without extra context.

**Goal:** every explanation and timing warning in the app is backed by a real passage from a trusted guide, with the correct source and page.

---

## Contents

0. What we're building
1. Setup (once)
2. Pipeline overview
3. Step 01: Register and download the sources
4. Step 02: Extract the text per page
5. Step 03: Clean the text
6. Step 04: Cut into candidate passages
7. Step 05: Review the candidates (agent or human)
8. Step 06: Build `knowledge.csv`
9. Step 07: Verify
10. Commit and clean up
11. Letting an AI agent do it
12. Reference
13. Definition of done

---

## 0. What we're building

At the end, the project contains **only two data files**:

```
data/
  knowledge.csv     # general pruning knowledge, the same for every fruit tree
  fruit_trees_types.csv        # when to prune each tree type, used only for the timing warning
```

Everything produced along the way (PDFs, extracted pages, candidates) lives in **`data/_work/`**. That folder is gitignored and can be deleted once the two files are verified.

### How the app uses them

| File | Used by | What it does | Affects branch colours? |
|---|---|---|---|
| `knowledge.csv` | Reason Writer (and Result Checker) | Supplies the passage and citation for every explanation. **One general knowledge base for all tree types** | No. Colours come only from the rules in `rules.py` |
| `fruit_trees_types.csv` | Web App, at the start | The user picks a **tree type** and a **season**. If the season isn't a good pruning season for that tree, the app shows a **🟡 yellow warning** saying when to prune, with the source | **No.** Only the warning is shown |

Example warning:

> 🟡 **Autumn isn't the right time to prune apple trees.**
> Best: late winter (February–March). You can still view the plan.
> *Source: UNH — Care of Mature Backyard Apple Trees, p.2*

Rule thresholds (e.g. how much can be removed in one season) go into `pruneguide/rules.py` as constants, with a comment naming the passage they come from:

```python
MAX_REMOVAL_SHARE = 0.25   # ncsu_p4_removal_limit: "<exact quote>"
WATER_SPROUT_MAX_DEG = 20  # tuned on test photos
```

---

## 1. Setup (once)

From the project root:

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt    # installs pypdf
```

All commands below assume the virtual environment is active and you're in the project root.

---

## 2. Pipeline overview

```
 01_download ──► 02_extract ──► 03_clean ──► 04_candidates ──► 05 REVIEW ──► 06_build_knowledge ──► 07_verify
   PDFs           raw text        paragraphs     candidates.csv    reviewed.csv    knowledge.csv          ✅ / ❌
   _work/pdf/     _work/pages/    _work/clean/   (_work/)          (_work/)        (data/)
                                                                       │
                                                                       └──► fruit_trees_types.csv (data/), written by hand
```

| Step | Script | Automatic? | Input → Output |
|---|---|---|---|
| 01 | `scripts/knowledge_base/01_download.py` | Yes (some sources by hand) | URLs in `kb_common.py` → `data/_work/pdf/<key>.pdf` |
| 02 | `scripts/knowledge_base/02_extract.py` | Yes | PDFs → `data/_work/pages/<key>.json` (raw text per page) |
| 03 | `scripts/knowledge_base/03_clean.py` | Yes | raw pages → `data/_work/clean/<key>.json` (paragraphs) |
| 04 | `scripts/knowledge_base/04_candidates.py` | Yes | paragraphs → `data/_work/candidates.csv` + first copy as `reviewed.csv` |
| 05 | — | **No: judgement** | Reviewer edits `reviewed.csv`; writes `data/fruit_trees_types.csv` |
| 06 | `scripts/knowledge_base/06_build_knowledge.py` | Yes | `reviewed.csv` → `data/knowledge.csv` |
| 07 | `scripts/knowledge_base/07_verify.py` | Yes | checks both CSVs against the raw pages; prints coverage |

Shared settings (source list, topic list, paths) are in **`scripts/knowledge_base/kb_common.py`**.

**Steps 01–04 and 06–07 are mechanical.** Only step 05 needs judgement, and that's the step to give an AI agent (section 11).

---

## 3. Step 01: Register and download the sources

### 3.1 Choose the sources

- **For `knowledge.csv`: general fruit-tree pruning guides**, since the knowledge base is the same for every tree. Prefer:
  - NC State, *Training and Pruning Fruit Trees*
  - Penn State, *Fruit Tree Pruning: A Rules-Based Approach*
- **Apple guides** (UMass, Utah State, UNH) only for rules that apply to fruit trees in general, or to confirm a rule from a second source.
- **For `fruit_trees_types.csv`:** guides that say when to prune each tree type offered in the dropdown.
- **2–3 sources are enough.** Add more only to fill gaps (the coverage table in step 07 shows them).

Quick check per source:

| Check | If it fails |
|---|---|
| Published by a university, extension service, government agency or national horticultural society | Skip it |
| Real text: you can select and copy a sentence in the PDF | Skip it (scans need OCR) |
| Covers pruning of **mature fruit trees** | Skip it if it's mostly planting, pests or young trees |
| Licence: short quotes with attribution are fine | Never commit the PDF itself |

### 3.2 Register a source

Add it to `SOURCES` in `scripts/knowledge_base/kb_common.py`. This is the **only** place sources are registered, and the `source` name is exactly what the app shows in citations:

```python
SOURCES = {
    "ncsu": {
        "source": "NC State — Training and Pruning Fruit Trees",   # shown in citations
        "url": "https://.../Training%20and%20Pruing%20Fruit%20Trees%20-%20North%20Carolina%20Extension.pdf",
        "kind": "pdf",     # "pdf" = downloaded by the script, "web" = save by hand
    },
    ...
}
```

The **key** (`ncsu`) is short, lowercase and unique. It names every file of that source and starts every passage ID.

### 3.3 Download

```bash
python scripts/knowledge_base/01_download.py            # all sources
python scripts/knowledge_base/01_download.py ncsu unh   # only these
```

Real output from our first run:

```
[ok]     ncsu: 1460 KB
[ok]     usu: 1717 KB
[ok]     unh: 3751 KB
[MANUAL] psu: web page: open it and use Print → Save as PDF
         → save as data/_work/pdf/psu.pdf
[MANUAL] umass: download failed: curl: (56) The requested URL returned error: 403
         → save as data/_work/pdf/umass.pdf
```

- **`[MANUAL]`** means the site is a web page or blocks scripts. Open the URL in a browser and save the PDF as `data/_work/pdf/<key>.pdf` (for a web page: *Print → Save as PDF*). Then continue with step 02.
- If Python fails with an SSL certificate error, the script automatically retries with `curl`.

---

## 4. Step 02: Extract the text per page

```bash
python scripts/knowledge_base/02_extract.py
```

```
[ok]    ncsu: 16 pages → ncsu.json
[ok]    unh: 5 pages → unh.json
[ok]    usu: 5 pages → usu.json
```

**Output:** `data/_work/pages/<key>.json`, the raw text of every page:

```json
{
  "1": "Training\nand Pruning\nFruit Trees\nNorth Carolina Cooperative Extension Service ...",
  "2": "...",
  ...
}
```

- Page numbers are the **PDF page index starting at 1**. These are the page numbers used in citations.
- **This file is the reference** that step 07 checks every passage against. Never edit it.
- The script warns about pages with almost no text: those are images or scans, so check them by hand.

**Check:** open the PDF and the JSON side by side for 2 pages. The text should match (line breaks may differ).

---

## 5. Step 03: Clean the text

```bash
python scripts/knowledge_base/03_clean.py
```

```
[ok]    ncsu: 83 paragraphs, 1 header/footer lines removed → ncsu.json
```

**What it does,** without changing any wording:

| Problem in raw PDF text | Fix |
|---|---|
| Ligatures and invisible characters (`ﬁ`, soft hyphens, tabs) | Replaced (`fi`, removed, single space) |
| Headers/footers repeated on every page | Lines that appear on ≥ half the pages are removed |
| Page-number lines (`3`, `Page 3 of 8`) | Removed |
| Words split at line ends (`prun-` / `ning`) | Rejoined (`pruning`) |
| Text wrapped into short lines | Rebuilt into paragraphs |
| Decorative first letter on its own line (`M` / `any growers…`) | Rejoined (`Many growers…`) |
| Headings | Detected and stored as the paragraph's `section` |

**Output:** `data/_work/clean/<key>.json`:

```json
{
  "4": [
    {"section": "Dormant Pruning vs. Summer Pruning", "text": "During the fall, energy (as carbohydrates) is stored primarily in the trunk and root system ..."},
    ...
  ]
}
```

---

## 6. Step 04: Cut into candidate passages

```bash
python scripts/knowledge_base/04_candidates.py
```

```
[ok]    ncsu: 68 candidates
[ok]    unh: 26 candidates
[ok]    usu: 28 candidates

122 candidates → data/_work/candidates.csv
Copied to data/_work/reviewed.csv. Review that file next (step 05).
```

**What it does:**

- Joins short paragraphs of the same section and page until a passage has **≥ 40 words**.
- Splits passages over **250 words** at sentence boundaries (~150 words each).
- **Suggests topics** from keywords (`suggested_topics`). Only a hint; often wrong or missing.
- Flags passages that mention months, seasons or dormancy (`timing_hint = yes`), which are useful for `fruit_trees_types.csv`.

**Output:** `data/_work/candidates.csv`, one row per candidate. It's regenerated on every run. On the first run it's also copied to **`data/_work/reviewed.csv`**, the file you edit in step 05. **`reviewed.csv` is never overwritten**, so your review is safe if you rerun step 04.

| Column | Filled by | Meaning |
|---|---|---|
| `cand_id` | script | `<key>_p<page>_c<number>` |
| `key`, `source`, `url`, `page` | script | Where the passage comes from |
| `section` | script | Heading it was found under |
| `words` | script | Length |
| `suggested_topics` | script | Keyword guess, e.g. `water_sprouts\|dead_damaged_wood` |
| `timing_hint` | script | `yes` if it mentions timing |
| `text` | script | The passage |
| **`keep`** | **reviewer** | `yes` to include it in `knowledge.csv`, empty or `no` to drop it |
| **`topic`** | **reviewer** | Exactly one topic from the topic list |
| **`notes`** | **reviewer** | Optional remarks |

---

## 7. Step 05: Review the candidates (agent or human)

This is the only step that needs judgement. Open `data/_work/reviewed.csv` (Google Sheets, or Excel saved as **CSV UTF-8**) and go through every row.

### 7.1 For each row, decide

| Situation | Action |
|---|---|
| A clear pruning rule or explanation that applies to **fruit trees in general** | `keep = yes`, set `topic` |
| Title page, table of contents, author list, references, figure captions on their own | Leave `keep` empty |
| Planting, pests, young-tree training, or one species only | Leave `keep` empty |
| Starts mid-sentence (continues from the previous page) | Drop it, or add the missing subject in `[square brackets]` at the start |
| Covers **two topics** | Duplicate the row: keep one topic per copy, and trim each copy's `text` to its part (cut whole sentences only) |
| Starts or ends with off-topic sentences | Trim whole sentences from the start or end of `text` |
| Mentions **when** to prune a specific tree | Use it for `fruit_trees_types.csv` (7.4); keep it in `knowledge.csv` only if it also states a general rule |

### 7.2 Allowed and forbidden edits to `text`

| ✅ Allowed | ❌ Forbidden |
|---|---|
| Trim whole sentences from the start or end | Rewording, paraphrasing or "improving" sentences |
| Add a missing subject in `[square brackets]` | Changing any number or unit ("one-fourth" stays "one-fourth") |
| Remove leftover layout junk (`•`, stray page headings) | Combining text from different pages or sources |
| | Adding advice that isn't in the text |
| | Writing a passage from memory |

Step 07 fails any passage whose text isn't on its page, so forbidden edits are caught.

### 7.3 Figures

If a drawing holds key advice (where to cut, branch collar), add a **new row** by hand:

| cand_id | key | page | text | keep | topic |
|---|---|---|---|---|---|
| `manual` | `ncsu` | `6` | `[Figure] A correct cut is made just outside the branch collar …` | `yes` | `cut_technique` |

The text must start with `[Figure]` and describe only what the drawing shows. Step 07 can't check figure rows against the page, so a human must check every one.

### 7.4 Write `fruit_trees_types.csv`

From rows with `timing_hint = yes`, write `data/fruit_trees_types.csv` by hand, **one row per good pruning window**:

```csv
species,fruit_group,season,months,notes,source,url,page
apple,pome,winter,February–March,"<what the guide says about this window>",UNH — Care of Mature Backyard Apple Trees,https://extension.unh.edu/...,2
apple,pome,summer,July–August,"<...>",NC State — Training and Pruning Fruit Trees,https://...,4
```

(Months, pages and sources above are illustrative. Use what the guides actually say.)

| Column | Rule |
|---|---|
| `species` | Exactly as in the app's dropdown: `apple`, `pear`, `cherry`, `plum`, ... |
| `fruit_group` | `pome` (apple, pear, quince) or `stone` (cherry, plum, apricot, peach) |
| `season` | One of `winter`, `spring`, `summer`, `autumn`. **The app compares this with the user's input** |
| `months` | Shown to the user, e.g. `February–March` |
| `notes` | What the guide says about this window, in its own words |
| `source`, `url`, `page` | Copy from the candidate row |

- A tree with two good windows (e.g. main winter pruning + light summer pruning) gets **two rows**. The warning appears only if the user's season matches none of them.
- Only offer tree types in the dropdown that have at least one row.

### 7.5 Example

Before (from `candidates.csv`):

| cand_id | page | suggested_topics | timing_hint | text (start) | keep | topic |
|---|---|---|---|---|---|---|
| ncsu_p1_c001 | 1 | | | Training and Pruning Fruit Trees North Carolina Cooperative Extension… | | |
| ncsu_p4_c008 | 4 | water_sprouts | yes | …the dormant pruned tree with fewer growing points responds by producing many new vigorous, upright shoots, called water sprouts… | | |

After review:

| cand_id | page | text (start) | keep | topic | notes |
|---|---|---|---|---|---|
| ncsu_p1_c001 | 1 | Training and Pruning Fruit Trees… | | | title page |
| ncsu_p4_c008 | 4 | …the dormant pruned tree… water sprouts… | yes | water_sprouts | also used for fruit_trees_types.csv |

---

## 8. Step 06: Build `knowledge.csv`

```bash
python scripts/knowledge_base/06_build_knowledge.py
```

```
[ok]    41 passages → data/knowledge.csv. Run 07_verify.py next.
```

**What it does:**

- Takes every `reviewed.csv` row with `keep = yes`.
- Checks the source key, topic and page; on any problem it **writes nothing** and lists the rows to fix.
- Gives each row a stable **ID**: `<key>_p<page>_<topic>`, `_fig` for figures, `_2`, `_3` for repeats. When re-run, rows with the same text keep their old ID, and old IDs are never reused.
- Writes `data/knowledge.csv`:

```csv
id,topic,source,url,page,text
ncsu_p4_water_sprouts,water_sprouts,NC State — Training and Pruning Fruit Trees,https://...,4,"During the fall, energy (as carbohydrates) is stored primarily in the trunk and root system ..."
unh_p1_cut_technique,cut_technique,UNH — Care of Mature Backyard Apple Trees,https://...,1,"..."
```

**Don't edit `knowledge.csv` by hand.** Fix `reviewed.csv` and run step 06 again.

---

## 9. Step 07: Verify

```bash
python scripts/knowledge_base/07_verify.py
```

**Checks:**

| File | Check |
|---|---|
| both | UTF-8, exact column headers, no empty required cells |
| `knowledge.csv` | Unique IDs in the right format; topic in the topic list; source and URL match `kb_common.py` |
| `knowledge.csv` | **The text really appears on its page** in `data/_work/pages/<key>.json` (ignoring spacing, punctuation and `[bracketed]` additions). Skipped for `[Figure]` rows |
| `fruit_trees_types.csv` | `season` is one of the four values; species belongs to its fruit group; page is a number |

**Output:** a coverage table, then ✅ or the list of failures:

```
knowledge.csv: 41 passages from 3 sources

  topic                  rows  sources
  water_sprouts             3  ncsu, unh, usu
  inward_growth             2  ncsu, usu
  crossing_branches         0  —  ⚠️ needed by a rule
  ...

fruit_trees_types.csv: 3 rows
  apple      good seasons: winter, summer

✅ All checks passed
```

A changed passage fails like this (tested by changing one word):

```
❌ 1 failure(s):
  - knowledge.csv line 2 (ncsu_p4_water_sprouts): text NOT found on page 4 of ncsu (invented, changed or wrong page?)
```

**Target coverage:** every topic marked ⚠️ has at least 1 passage, ideally 2 from different sources. If a topic stays at 0, find another source and repeat from step 01.

**If sources disagree** (e.g. different removal limits): keep both passages, use the **more cautious** value in `rules.py`, and note the disagreement in the comment.

---

## 10. Commit and clean up

1. **Human spot check:** compare 5–10 random rows of `knowledge.csv`, plus every `[Figure]` row and every `fruit_trees_types.csv` row, with the PDF.
2. **Commit only the two CSV files** (plus script changes, if any):

```bash
git add data/knowledge.csv data/fruit_trees_types.csv
git commit -m "Add knowledge base: 41 passages from ncsu, unh, usu; timing for apple"
```

3. `data/_work/` stays local and gitignored. Keep it while you might still re-check or add rows (step 07 needs the raw pages), and delete it when the files are final.

### Adding a source later

Register it in `kb_common.py` → run 01–04 → copy its new rows from `candidates.csv` into `reviewed.csv` (step 04 won't overwrite your review) → review → 06 → 07.

---

## 11. Letting an AI agent do it

The scripts do the mechanical work. An AI agent is most useful for **step 05 (review)**, and it can also run the scripts. Two safeguards are mandatory:

1. **The agent works only from the extracted text** (`candidates.csv` / `pages/*.json`), never from memory. Otherwise it writes plausible quotes with made-up page numbers.
2. **Step 07 checks every row**, and **a human spot-checks** before anything is committed.

### Workflow

| Step | Who |
|---|---|
| Choose and register sources (3.1–3.2) | Team |
| Run 01; save `[MANUAL]` sources by hand | Agent, then a human for blocked sites |
| Run 02, 03, 04 | Agent |
| **Review `reviewed.csv` and write `fruit_trees_types.csv` (step 05)** | **Agent** |
| Run 06 and 07, fix all failures | Agent |
| Report coverage, gaps and disagreements | Agent |
| Spot-check and approve (section 10) | **Human** |
| Commit | Human, or the agent when explicitly asked |

With several sources, one agent per source can review in parallel. Each starts without our context, so this file is its complete instruction.

### Rules for the agent

1. Use only text from `data/_work/`. Never write passages from memory or other sources.
2. Edit `text` only as allowed in 7.2. Add `[Figure]` rows only when a human has described the figure or the agent can see the image.
3. Use only topics and season values from the reference section. If something doesn't fit, write it in `notes` and report it.
4. Don't edit `knowledge.csv` or the files in `pages/` directly.
5. Run step 07 after every batch and fix every failure before reporting.
6. Report: rows kept per source, the coverage table, gaps (⚠️ topics), disagreements between sources, and every `[Figure]` and `fruit_trees_types.csv` row for human checking.
7. Don't commit or push unless explicitly asked.

### Prompt to give the agent

```
You are building the PruneGuide knowledge base. Follow docs/adding_sources.md exactly.

1. Activate .venv and run scripts 01–04 (sections 3–6). List any [MANUAL] downloads you couldn't do.
2. Review data/_work/reviewed.csv as described in section 7: set keep/topic, trim or split rows,
   and write data/fruit_trees_types.csv from rows with timing_hint = yes.
3. Run scripts/knowledge_base/06_build_knowledge.py and scripts/knowledge_base/07_verify.py; fix every failure.
4. Report rows kept per source, the coverage table, gaps, disagreements between sources,
   and all [Figure] and fruit_trees_types.csv rows for human checking.

Use only text from data/_work/. Never write passages from memory. Do not commit.
```

---

## 12. Reference

### Topic list

Defined in `scripts/knowledge_base/kb_common.py` (`TOPICS`). Use only these. To add one, agree with the team and add it there and here.

| Topic | Covers |
|---|---|
| `water_sprouts` | Vigorous upright shoots from the trunk or limbs |
| `suckers` | Shoots from the roots or rootstock |
| `inward_growth` | Branches growing toward the centre of the tree |
| `crossing_branches` | Branches that cross or rub |
| `narrow_crotch` | Narrow angles where branches join, weak attachments |
| `downward_branches` | Hanging or downward-growing branches |
| `competing_leaders` | Two or more tops competing with the main leader |
| `dead_damaged_wood` | Dead, broken or diseased wood (shown as a general tip) |
| `cut_technique` | Where and how to cut: branch collar, stubs, thinning vs heading cuts |
| `removal_limit` | How much can be removed in one season |
| `tree_shape` | Central leader, open centre, modified leader |
| `general_principles` | Why prune, overall approach, light and air in the canopy |

Topics needed by the rules (marked ⚠️ in step 07 if missing): `water_sprouts`, `inward_growth`, `crossing_branches`, `narrow_crotch`, `removal_limit`, `cut_technique`.

### Season values

`winter` · `spring` · `summer` · `autumn`. The same values are used in the app's dropdown.

### Fruit groups

| Value | Species |
|---|---|
| `pome` | apple, pear, quince |
| `stone` | cherry, plum, apricot, peach |

### CSV rules

- **UTF-8.** In Excel use *Save As → CSV UTF-8*; Google Sheets is safer.
- Comma-separated; cells with commas or quotes are wrapped in `"…"`, and a `"` inside text is written `""`.
- **Turn off auto-formatting:** Excel turns `2-3` or `Feb–Mar` into dates. Format columns as text first.
- No line breaks inside cells.

### Files

| Path | In git? | Made by |
|---|---|---|
| `scripts/knowledge_base/kb_common.py` | ✅ | Team (sources, topics, paths) |
| `scripts/knowledge_base/01_download.py` … `07_verify.py` | ✅ | — |
| `data/knowledge.csv` | ✅ | Step 06 |
| `data/fruit_trees_types.csv` | ✅ | Step 05 (by hand) |
| `data/_work/pdf/`, `pages/`, `clean/` | ❌ | Steps 01–03 |
| `data/_work/candidates.csv` | ❌ | Step 04 (regenerated) |
| `data/_work/reviewed.csv` | ❌ | Step 04 (first copy), then step 05 |

---

## 13. Definition of done

- [ ] Sources chosen and registered in `kb_common.py`
- [ ] Steps 01–04 run; `[MANUAL]` sources saved by hand
- [ ] `reviewed.csv` fully reviewed: every kept row has one topic and unchanged wording
- [ ] `fruit_trees_types.csv` written: every tree type in the dropdown has ≥ 1 row with a source
- [ ] `07_verify.py` passes with 0 failures
- [ ] No ⚠️ topics left (or gaps listed and accepted by the team)
- [ ] Human spot check done (5–10 rows, all `[Figure]` and `fruit_trees_types.csv` rows)
- [ ] Only `data/knowledge.csv` and `data/fruit_trees_types.csv` committed

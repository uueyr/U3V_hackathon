# PruneGuide — High-Level Architecture

**AI sees the tree, rules from university guides decide what to cut, and AI explains every decision with a source.**
Fully automatic: the user only picks tree type and season and uploads a photo. No drawing, no fixing.

> **Important change, attention Vlad!!**
> We switched from the first plan, where the **user draws or picks the branches by hand**, to a structure where **AI detects the tree and its branches automatically** from the photo. Why:
> - **Simpler for the user:** drawing every branch was the hardest, slowest step for someone with no experience. Now they just upload a photo.
> - **Real AI use:** at an AI hackathon, "AI sees the tree" is much stronger than manual input, while the cut decisions stay with rules from the guides.
> - **More information:** detection also measures branch thickness, which hand-drawn lines can't, so the rules can tell thin shoots from main limbs.
>
> What did **not** change: the rules still decide the colours, the AI still only explains them, and `knowledge.csv` / `fruit_trees_types.csv` are used as before. If detection fails, the app asks for a better photo instead of asking the user to draw.

## Contents

- [Diagram](#diagram)
- [Blocks](#blocks)
- [How it works, step by step](#how-it-works-step-by-step)
- [The handover: TreeParts](#the-handover-treeparts)
- [Cut certainty](#cut-certainty)
- [Why a branch is yellow](#why-a-branch-is-yellow)
  - [Big cuts on main limbs](#big-cuts-on-main-limbs)
- [Not too much in one year](#not-too-much-in-one-year)
- [Borderline cases](#borderline-cases)
- [Dead-wood tip](#dead-wood-tip)
- [Parameters](#parameters)
- [Repository structure](#repository-structure)
- [Frontend communication](#frontend-communication)
- [Next steps](#next-steps)
- [Risks](#risks)

## Diagram

```mermaid
flowchart LR
    U([User]) --> S1["1 · Web App<br/>tree type, season, photo"]
    PT[(Fruit Tree Types)] --> S1
    S1 --> S2["2 · Tree Detection<br/>AI"]
    S2 --> S3["3 · Branch Measuring<br/>+ quality check"]
    S3 --> S4["4 · Branch Colouring<br/>rules"]
    S3 ~~~ KB[(Pruning Guides Library)]
    KB -.-> S4
    KB -.-> LLM[Sentence Generator<br/>local LLM]
    LLM -.-> RX[(Reviewed Explanations)]
    S4 --> S5["5 · Reason Writer"]
    KB --> S5
    RX --> S5
    S5 --> S6["6 · Web App<br/>plan + walk-through"]
    S6 --> S7(["7 · User prunes the tree"])
    S7 --> S8["8 · Result Checker<br/>after photo"]
    KB --> S8
    S8 --> S9["9 · Web App<br/>verdict"]
```

Solid arrows run for every photo. Dotted arrows are **prepared once, before the app runs**: the rules are written from the guides, and the LLM writes the explanation texts from the guide passages, which we review and save. If a photo fails the quality check, the app asks for a better photo instead of continuing.

## Blocks

| Block | Does | AI? | Why | Code |
|---|---|---|---|---|
| Web App | Tree type + season, photo upload with photo tips, interactive plan (hover → certainty), original/plan toggle, walk-through, verdict | — | One local app on `localhost` | `app.py`, `render.py` (Plotly) |
| Fruit Tree Types | Supported tree types and their good pruning seasons, with source. A new tree type = one new row | — | Season wrong → 🟡 warning with the right time; colours unchanged | `data/fruit_trees_types.csv` |
| Tree Detection | Finds the tree in the photo and separates it from the background (mask), without any user input | ✅ segmentation | The user only uploads a photo | `detect.py` |
| Branch Measuring | Mask → skeleton → branches with length, thickness, angles, parent, role (trunk, leader, scaffold…) as ratios. Includes the **quality check** | — | Exact, testable numbers for the rules | `measure.py` |
| Branch Colouring | Applies the rules and computes a **cut certainty** (0–100%) per branch: 🟢 keep · 🟡 be careful · 🔴 cut + cut mark | — | Same input → same colours; every colour has a rule, a source and a certainty | `rules.py` |
| Pruning Guides Library | 80 passages from 5 university guides, with page numbers | search | Evidence and citations from real guides | `data/knowledge.csv` |
| Reason Writer | Picks the reviewed explanation for each decision, adds branch details and the guide source | — | Every text the user sees was checked by us; citations come from data | `explain.py` |
| Sentence Generator | Writes the ~20 explanation texts (rule × reason) from the guide passages, once; we review and save them. Available live for anything new | ✅ LLM | Plain language for a non-expert | Ollama, `scripts/build_explanations.py` |
| Reviewed Explanations | The ~20 checked explanation texts | — | Instant, consistent, works even if Ollama is off | `data/explanations.json` |
| Result Checker | "After" photo through detection + measuring, compared with the plan → checklist | — | Verifiable outcome | `verify.py` |

## How it works, step by step

| # | Block | What happens |
|---|---|---|
| 1 | Web App + Fruit Tree Types | User picks tree type and season. Wrong season → 🟡 warning with the right time and source. User uploads a leafless photo, following the photo tips |
| 2 | Tree Detection | AI finds the tree and separates it from the sky or background, automatically |
| 3 | Branch Measuring | Code turns the tree outline into branches with length, thickness, angles and roles, all relative to tree size. **Quality check:** if the result doesn't look like a tree (no clear trunk, too few branches, tree cut off at the edge), the app asks for a better photo with specific tips instead of showing a plan |
| 4 | Branch Colouring | Rules check every branch and compute its **cut certainty** = the lowest of detection confidence, rule margin and view reliability. ≥ 75% → 🔴, 40–75% → 🟡, otherwise 🟢. Never auto-🔴 on trunk, leader or main limbs |
| 5 | Reason Writer | For each decision: the reviewed explanation (written by the LLM from the guide passages, checked by us) + branch details + guide name and page |
| 6 | Web App | Interactive coloured photo: **pointing at any branch shows its colour, rule and cut certainty** (e.g. "🔴 Cut · 95%", "🟢 Keep · 8%"). **Original / Plan button** switches between the plain photo and the coloured branches. Plus the branch list, the guided walk-through (all 🔴, then all 🟡 with Cut / Keep) and a fixed **dead-wood tip** with signs to look for |
| 7 | User | Prunes the whole tree in one go, then clicks "I'm done" |
| 8 | Result Checker | User uploads one "after" photo; it is detected and measured like steps 2–3 and compared with the plan |
| 9 | Web App | Verdict: ✅ Done · ⚠️ Partly done · ❌ Problems, each check with its source |

## The handover: `TreeParts`

`TreeParts` is the tree as data: **Tree → Parts** (trunk, leader, main limbs, side branches, twigs), each with its measurements. Branch Measuring produces it, and everything after it only reads it. Rules and app can be built on hand-written `TreeParts` files before detection works, and saved `TreeParts` files for the demo photos act as a hidden safety net for the live demo.

```python
class Branch(BaseModel):
    id: int
    role: Literal["trunk", "leader", "scaffold", "side", "twig"]
    parent_id: int | None
    points: list[tuple[int, int]]   # centre line, base → tip (pixels)
    length: float                   # relative to tree height
    thickness: float                # relative to trunk thickness
    angle_from_vertical: float      # degrees, at the base
    fork_angle: float | None        # angle to the parent at the fork
    confidence: float               # how sure detection is about this branch (0–1)

class BranchDecision(BaseModel):    # output of Branch Colouring
    branch_id: int
    colour: Literal["green", "yellow", "red"]
    rule_id: str                    # e.g. "R02_water_sprout"
    cut_certainty: float            # 0–1, shown as % on hover
    yellow_reasons: list[Literal[   # why it is yellow (empty unless yellow)
        "unclear_in_photo", "borderline", "depth_unknown",
        "judgement", "too_much_this_year", "big_cut"]] = []
    proposed_action: str | None     # borderline only, e.g. "Keep it: it can fill the gap"
    cut_point: tuple[int, int] | None

class TreeParts(BaseModel):
    branches: list[Branch]
    image_size: tuple[int, int]
    quality_ok: bool
    quality_issues: list[str]       # e.g. "tree cut off at the top", "no clear trunk"
```

## Cut certainty

Shown when the user points at a branch. The rules give yes/no; the certainty says how solid that yes is.

| Factor | Meaning | Example |
|---|---|---|
| Detection confidence | How sure the AI is that this is one real branch | clear against sky 0.95 · blurry or overlapping 0.6 |
| Rule margin | How clearly the measurement passes the threshold | water sprout at 4° (limit 20°) 1.0 · at 18° 0.55 |
| View reliability | How much the rule depends on depth a photo can't show | upright / hanging 1.0 · crossing / inward 0.7 |

`cut certainty = lowest of (detection confidence, rule margin, view reliability)` → ≥ 75% 🔴 · 40–75% 🟡 · < 40% 🟢.
Taking the lowest (instead of multiplying) means a branch only becomes 🟡 when one thing is really doubtful. Shown on **every** branch, always as "how sure we are it should be cut".
Exceptions: narrow-angle forks and the "too much in one year" downgrade are always 🟡.

At first it is a confidence score, not a measured probability. It is checked against hand-coloured reference photos (do "90% sure" branches match the reference ~90% of the time?) and the factors are adjusted if not.

## Why a branch is yellow

Every 🟡 branch shows its reason(s) on hover, with what to do. The texts are fixed in code (no AI).

**Principle: the user must be able to finish the job alone.** "Be careful" never means "ask an expert". Every 🟡 gives one simple check the user can do at the tree, and a clear action for each answer, backed by a guide.

| Reason | When | Check at the tree → action | Guides |
|---|---|---|---|
| Not sure from the photo | Detection unsure it is one branch, or it looks foreshortened (pointing at the camera) | Find the branch from the photo's angle. **Does it grow straight up from a limb?** → cut it where it starts. **Grows sideways or outward?** → keep it | nebraska_p8_water_sprouts |
| Borderline | Measurement inside the rule's borderline band (a parameter per rule, e.g. ±3° around 20°) | A **proposed action** chosen from the branch's surroundings (see *Borderline cases*) | per rule |
| Photo can't show depth | Crossing or inward-growth rules | **Crossing:** do the two branches touch or rub (worn bark)? → yes: cut the thinner one at its base · no: keep both. **Inward:** standing under the tree, does it grow toward the middle? → yes: cut it · no: keep it | nebraska_p7_crossing_branches, nebraska_p8_inward_growth |
| Narrow fork | Fork angle below the limit | Look into the fork. **Bark wedged in the fork, or a crack?** → cut the thinner of the two limbs (see *how to cut a big branch* below) · **solid, wood grown together?** → keep it | utah_p18_narrow_crotch, ohio_p9_narrow_crotch, nebraska_p8_narrow_crotch |
| Too much in one year | Cutting every red would remove more than one-third of the tree (or more than 3 large branches) | Leave it; cut next year (see *Not too much in one year*) | nebraska_p8_removal_limit_2 |
| Big cut | A main limb matches a rule | See *Big cuts on main limbs* below | — |

### Big cuts on main limbs

A main limb is never auto-🔴 because removing it changes the whole tree. Instead the app gives the user a short decision list and, if the answer is "cut", exact instructions:

**Cut it if any of these is true:**
- It **rubs** another main limb → cut the thinner of the two (`nebraska_p7_crossing_branches`)
- It has **dark, blackened or sunken patches**, or a **gummy dead area** going around most of it (`utah_p9_dead_damaged_wood`, `pnw_p15_dead_damaged_wood`)
- The tree has **more than four or five main limbs** and this one crowds the others ("Four main scaffold limbs … are enough; a fifth limb crowds", `pnw_p6_tree_shape`)
- It **grows into the centre** and shades it (`nebraska_p8_inward_growth`)

**Otherwise keep it** this year.

**How to cut a big branch** (shown when the answer is "cut"):
1. First cut partway through from **underneath**, a little away from the trunk, so the bark doesn't tear (`pnw_p5_cut_technique`, `ohio_p7_cut_technique`).
2. Then cut **from above**, slightly further out, so the branch falls.
3. Remove the short stub with a final cut **just outside the branch collar** (the raised ring at its base). Leave no stub, and don't cut flush with the trunk (`pnw_p3_cut_technique`, `pnw_p4_cut_technique`).
4. **No wound paint** (`nebraska_p5_cut_technique_2`).
5. It counts toward the **3 large branches per year** limit (`nebraska_p8_narrow_crotch`).

**Wrong season is not a yellow reason.** It shows a 🟡 warning banner above the plan with the right time to prune; branch colours stay unchanged.

Example hover: `Branch ⑨ · 🟡 Be careful · 58% sure — Why yellow: seems to cross branch ⑤, the photo can't show if they touch — What to do: check at the tree; if they rub, cut the weaker one.`

## Not too much in one year

The guides say to remove no more than one-third of the tree per year (`nebraska_p8_removal_limit_2`) and at most 3 large branches (`nebraska_p8_narrow_crotch`). When the 🔴 branches together would go over that limit, the app **keeps the most certain ones red and moves the rest to next year**:

1. Sort all 🔴 branches by cut certainty, highest first (the ones closest to "definitely cut" come first).
2. Add them one by one, summing their share of the tree (length × thickness), and counting large branches.
3. As long as the total stays within `MAX_REMOVAL_SHARE` and `MAX_LARGE_CUTS`, the branch stays 🔴 **cut this year**.
4. Every 🔴 branch that would go over the limit becomes 🟡 **Be careful**, reason *too much in one year*, proposed action **"Leave it; cut next year"**.
5. Equal certainty: the branch with more wood goes first, because it frees more space and light.

Example: six red branches with certainties 95 %, 92 %, 88 %, 80 %, 78 %, 76 %. The first four add up to 31 % of the tree, the fifth would bring it to 36 %: the first four stay 🔴, the last two become 🟡 *"cut next year"*.

## Borderline cases

Inside a rule's borderline band the branch is 🟡 **Be careful**, and secondary checks on its surroundings choose a **proposed action**, each backed by a guide.

**Secondary checks** (measured from the `TreeParts`, distances as a share of tree height):

| Check | Measured as | Parameter (start) |
|---|---|---|
| Crowded | another branch within a short distance | `CROWDED_DISTANCE` (0.05) |
| Free space around | no branch within a larger distance | `FREE_SPACE_DISTANCE` (0.12) |
| Touching | smallest gap between two branches | `TOUCH_DISTANCE` (0.01) |
| Shades branches below | another branch directly underneath | `SHADE_DISTANCE` (0.08) |
| Thin | thickness compared with its parent | `THIN_RATIO` (0.3) |
| Centre crowded | branches in the middle of the crown | `CENTRE_CROWDED_COUNT` (4) |

**Proposed actions:**

| Rule (band parameter) | Situation | Proposed action | Guide |
|---|---|---|---|
| R02 water sprout (`WATER_SPROUT_BAND_DEG` = 3) | crowded or thin | Cut it | pnw_p17_water_sprouts |
| | free space around | Keep it: it can fill the gap as a new fruiting branch | utah_p6_water_sprouts |
| | neither | Check at the tree: if it grows straight up, cut it | nebraska_p8_water_sprouts |
| R03 into the centre (`INWARD_BAND` = 0.05) | centre crowded | Cut it: the centre needs light | pnw_p17_inward_growth |
| | centre open | Keep it for now | utah_p6_inward_growth |
| R04 crossing, near miss (`TOUCH_DISTANCE`) | gap below the limit | Cut the weaker one: they will rub | nebraska_p7_crossing_branches |
| | clear gap | Keep both: they don't touch | ohio_p13_crossing_branches |
| R05 narrow fork (`NARROW_FORK_BAND_DEG` = 5) | thin branch | Keep it | ohio_p9_narrow_crotch |
| | thick branch | Look into the fork: bark wedged in or a crack → cut the thinner limb (big-branch method) · solid → keep it | utah_p18_narrow_crotch |
| R07 hanging (`HANGING_BAND_DEG` = 10) | shades branches below | Cut back to an upward-growing side branch | ohio_p20_downward_branches |
| | nothing below | Keep it | ohio_p20_downward_branches |

Example hover: `Branch ⑪ · 🟡 Be careful · 60% — Why: almost a water sprout (19°, limit 20°) — Proposed action: keep it, there is free space around it, so it can become a new fruiting branch — Source: Utah State HG 363, p.6`

## Dead-wood tip

Geometry can't see whether a branch is dead, so for now the app shows a fixed tip next to every plan (no AI), with its sources:

> **Also check for dead, broken or diseased branches and remove them every year.** Look for dark, blackened and sunken patches on the bark; blackened shoots that still hold dead leaves in winter; and gummy, dead areas, mostly on cherries. If such an area goes around most of a branch, cut off the whole branch.
> *Sources: Nebraska EC1233 p.7 · Utah State HG 363 p.9 · PNW 400 p.15*

An AI dead-wood check (vision model on each branch) is a possible later add-on; it would only ever add 🟡, never 🔴.

## Parameters

Every threshold is a named setting in one file (`pruneguide/config.py`), with its source, so it can be changed without touching the rules.

| Parameter | Start value | Source |
|---|---|---|
| `WATER_SPROUT_MAX_DEG` | 20 | tuned on test photos |
| `HANGING_MIN_DEG` | 110 | tuned on test photos |
| `NARROW_FORK_DEG` | 45 | nebraska_p6, pnw_p2 |
| `MAX_REMOVAL_SHARE` | 1/3 | nebraska_p8 |
| `MAX_LARGE_CUTS` | 3 | nebraska_p8 |
| `CROSSING_DEFAULT` | yellow (red only if obvious) | 2D photo can't show depth |
| `PROTECT_MAIN_LIMBS` | True | big cuts need judgement |
| `CERTAINTY_COMBINE` | lowest | — |
| `RED_FROM` / `YELLOW_FROM` | 75 % / 40 % | checked against reference photos |
| `VIEW_RELIABILITY_CLEAR` / `_AMBIGUOUS` | 0.9 / 0.7 | — |
| Borderline bands: `WATER_SPROUT_BAND_DEG`, `INWARD_BAND`, `NARROW_FORK_BAND_DEG`, `HANGING_BAND_DEG` | 3° · 0.05 · 5° · 10° | tuned on test photos |
| Secondary checks: `CROWDED_DISTANCE`, `FREE_SPACE_DISTANCE`, `TOUCH_DISTANCE`, `SHADE_DISTANCE`, `THIN_RATIO`, `CENTRE_CROWDED_COUNT` | 0.05 · 0.12 · 0.01 · 0.08 · 0.3 · 4 | tuned on test photos |
| `MAX_YELLOWS_IN_WALKTHROUGH` | all | — |

## Repository structure

```
U3V_hackathon/
├── app.py                     # Streamlit entry point: screens, session state, calls the pipeline
├── pruneguide/                # all app logic, plain Python
│   ├── config.py              # every parameter (thresholds, bands, limits, model names)
│   ├── models.py              # TreeParts, Branch, BranchDecision, Explanation, VerificationReport
│   ├── detect.py              # photo → tree mask (thresholding / SegFormer)
│   ├── measure.py             # mask → TreeParts + quality check
│   ├── rules.py               # TreeParts → BranchDecision (certainty, yellow reasons, actions, one-third limit)
│   ├── timing.py              # tree type + season → warning from fruit_trees_types.csv
│   ├── retrieve.py            # passage search in knowledge.csv (topic + embeddings)
│   ├── explain.py             # Reason Writer: passages + LLM (Ollama) + cache + fallback
│   ├── render.py              # Plotly figure: coloured branches, cut marks, hover, Original/Plan button
│   ├── texts.py               # fixed texts: yellow reasons, check → action, dead-wood tip, photo tips
│   └── verify.py              # Result Checker: before vs. after
├── data/
│   ├── knowledge.csv          # 81 guide passages (committed)
│   ├── fruit_trees_types.csv  # tree types + pruning seasons (committed)
│   ├── explanations.json      # reviewed explanation texts (committed)
│   └── _work/                 # PDFs, extracted pages, candidates (gitignored)
├── demo/
│   ├── photos/                # test and demo photos
│   ├── treeparts/             # saved TreeParts for the demo photos (safety net)
│   └── reference/             # hand-coloured reference for the accuracy numbers
├── scripts/
│   ├── 01_download.py … 07_verify.py, kb_common.py   # knowledge-base pipeline
│   ├── build_explanations.py  # generate the ~20 explanation texts for review
│   └── evaluate.py            # accuracy, angle consistency, certainty check
├── tests/                     # pytest: measure, rules, timing, retrieve, verify
├── docs/
│   ├── architecture_high_level.md
│   ├── adding_sources.md
│   ├── rules.md               # one card per rule
│   └── sources/               # the original guide files
├── logs/                      # one JSON per run (gitignored)
├── requirements.txt
├── README.md
└── .gitignore
```

- **One rule:** `app.py` only handles screens and state; every decision lives in `pruneguide/`, so it can be tested without the UI.
- The search index for 81 passages is built in memory at app start, so no index file is stored.
- To remove: `backend/work.py` (empty), `plan.md` and `detailed_plan.md` (outdated).

## Frontend communication

### The pieces

| Piece | Runs where | Talks to |
|---|---|---|
| **Browser** | User's browser at `localhost:8501` (or the laptop's address on the same Wi-Fi for a phone) | Streamlit server, over a websocket that Streamlit manages |
| **Streamlit server** | One Python process running `app.py` | Browser · `pruneguide/` functions (normal Python calls) |
| **Pipeline** (`pruneguide/`) | Same Python process | Segmentation and embedding models in memory · Ollama over HTTP |
| **Ollama** | Separate local server at `localhost:11434` | Pipeline only |

No custom API is needed: Streamlit handles browser ↔ Python, and the only HTTP call we make ourselves is to Ollama.

### How Streamlit works

- **Every user action reruns `app.py` from top to bottom.** A button that was clicked returns `True` on that rerun.
- **`st.session_state` is the app's memory** between reruns. Results are stored there and read back, never recomputed on a simple click.
- **Slow things load once:** `@st.cache_resource` for the segmentation model, embedding model, passages and explanation texts.
- **Per-photo results are cached by the photo's hash** (`@st.cache_data`), so the same photo is never analysed twice.

### Screens and what is stored

| Screen | Shows | Stored in `session_state` |
|---|---|---|
| 1 · Input | Tree type, season, season warning, photo tips, upload | `tree_type`, `season`, `photo` |
| 2 · Plan | Interactive coloured photo, summary, branch list, dead-wood tip | `tree_parts`, `decisions`, `explanations` |
| 3 · Walk-through | One branch at a time: why, check → action, how to cut, source; Cut / Keep for 🟡 | `step_index`, `choices` |
| 4 · Check | "After" photo upload, verdict and checklist | `after_parts`, `report` |

`screen` (1–4) in `session_state` decides which screen is drawn on each rerun.

### What happens on each action

| User action | Rerun? | What runs | What the user sees |
|---|---|---|---|
| Picks tree type or season | yes | `timing.py` lookup | 🟡 season warning or ✅ good time |
| Uploads photo | yes | `detect.py` → `measure.py` → quality check (spinner, ~2–6 s) | "Retake" message with tips, or continue |
| Clicks **Make plan** | yes | `rules.py` → `explain.py` (from saved texts; LLM only for anything new) → `render.py` | Coloured plan |
| **Points at a branch** | **no** | nothing: tooltip is inside the Plotly chart | Colour, cut certainty, why, proposed action |
| **Original / Plan button** | **no** | nothing: the chart hides/shows the branch lines itself | Plain photo ↔ coloured branches |
| Clicks a branch | yes | read from `session_state` (Plotly selection event) | Branch details opened in the side panel |
| Walk-through Next / Back, Cut / Keep | yes | read / write `session_state` | Next branch, updated summary |
| Clicks **I'm done** → uploads "after" photo | yes | `detect.py` → `measure.py` → `verify.py` | Verdict with checklist |

Hover and the Original/Plan button run **entirely in the browser**, so they are instant.

### Errors the user can see

| Situation | Shown |
|---|---|
| Photo not usable (quality check) | Which problem (e.g. "tree cut off at the top") and the photo tips |
| Ollama slow or not running | Saved explanation texts, or a template sentence from the passage; never an error |
| Unsupported file or empty upload | Short message under the upload field |

## Next steps

### Now

- [ ] Spot-check `data/fruit_trees_types.csv` (all 11 rows) and 5–10 rows of `data/knowledge.csv` against the PDFs
- [ ] Commit and push the knowledge base, scripts and docs (nothing is on GitHub yet)
- [ ] Write `pruneguide/models.py` with `TreeParts`, `Branch` and `BranchDecision`, and agree on it
- [ ] Take 5–10 leafless tree photos: plain sky, whole tree, one tree from 3–4 angles, plus one simulated "after" photo
- [ ] Set up the environment: pin versions in `requirements.txt`, `ollama pull qwen2.5:7b`, check speed on the demo laptop

### Build

- [ ] `pruneguide/config.py` with every parameter from the *Parameters* table
- [ ] Detection test: thresholding vs. SegFormer ("tree" and "not sky") on the real photos → pick the method
- [ ] `measure.py`: mask → skeleton → `TreeParts` with roles, ratios and the quality check
- [ ] `docs/rules.md` (one card per rule) → tests on hand-written `TreeParts` → `rules.py` with certainty, yellow reasons, borderline actions, big-cut list and the one-third limit
- [ ] App skeleton: tree type + season (warning from `fruit_trees_types.csv`), photo upload with photo tips
- [ ] Plotly overlay from a hand-written `TreeParts`: colours, numbers, cut marks, hover with certainty and reason, Original / Plan button
- [ ] Guide search: index `knowledge.csv`, `retrieve()`
- [ ] Explanations: generate the ~20 rule × reason texts with the LLM, review and fix them, save as the cache; template fallback
- [ ] Walk-through (all 🔴, then all 🟡 with check → action) and the dead-wood tip
- [ ] Connect: real photo → detection → rules → interactive plan, end to end

### Finish

- [ ] Result Checker matching ("after" photo: red branches gone, green ones still there)
- [ ] Result Checker screen with verdict and sources
- [ ] Colour 2–3 photos by hand following the guides (reference); tune thresholds; measure accuracy, angle consistency and whether "90 % sure" is right ~90 % of the time
- [ ] Save `TreeParts` for the demo photos (safety net); README with setup steps; delete the outdated `plan.md` and `detailed_plan.md`
- [ ] Slides, demo rehearsal, backup video

## Risks

| Risk | Fallback |
|---|---|
| Detection fails on a user's photo | Quality check → "please retake" with specific tips (plain sky, whole tree, level phone) |
| Detection struggles during the live demo | Hidden saved `TreeParts`s for the demo photos |
| Different photo angles give different results | Photo tips, normalising by trunk, depth-dependent rules → 🟡 |
| Local LLM slow or unavailable | Pre-generated, team-checked explanations + template sentence from the passage |

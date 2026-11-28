# PruneGuide — High-Level Architecture

**AI sees the tree, rules from university guides decide what to cut, and AI explains every decision with a source.**
Fully automatic: the user only picks the tree type and uploads a photo. The season comes from today's date. No drawing, no fixing.

> **Important change, attention Vlad!!**
> We switched from the first plan, where the **user draws or picks the branches by hand**, to a structure where **AI detects the tree and its branches automatically** from the photo. Why:
> - **Simpler for the user:** drawing every branch was the hardest, slowest step for someone with no experience. Now they just upload a photo.
> - **Real AI use:** at an AI hackathon, "AI sees the tree" is much stronger than manual input, while the cut decisions stay with rules from the guides.
> - **More information:** detection also measures branch thickness, which hand-drawn lines can't, so the rules can tell thin shoots from main limbs.
>
> What did **not** change: the rules still decide the colours, the AI still only explains them, and `knowledge.csv` / `fruit_trees_types.csv` are used as before. If detection fails, the app asks for a better photo instead of asking the user to draw.

## Contents

- [Overview (for the presentation)](#overview-for-the-presentation)
- [Diagram](#diagram)
- [Backend flow](#backend-flow)
- [Blocks](#blocks)
- [How it works, step by step](#how-it-works-step-by-step)
- [Photo decision tree](#photo-decision-tree)
- [The handover: TreeParts](#the-handover-treeparts)
- [Cut certainty](#cut-certainty)
- [Why a branch is yellow](#why-a-branch-is-yellow)
  - [Big cuts on main limbs](#big-cuts-on-main-limbs)
- [Not too much in one year](#not-too-much-in-one-year)
- [Borderline cases](#borderline-cases)
- [Dead-wood tip](#dead-wood-tip)
- [Models](#models)
- [Parameters](#parameters)
- [Plan screen](#plan-screen)
- [Saved plan (PDF)](#saved-plan-pdf)
- [Repository structure](#repository-structure)
  - [main.py: one pipeline, step by step](#mainpy-one-pipeline-step-by-step)
- [Scripts](#scripts)
- [Frontend communication](#frontend-communication)
- [Next steps](#next-steps)
- [Risks](#risks)

## Overview (for the presentation)

```mermaid
flowchart LR
    U([User]) --> A["Picks the tree type<br/>and takes a photo"]
    subgraph SEE ["AI sees"]
        direction LR
        B["Finds the tree<br/>in the photo"] --> C["Measures every branch<br/>length · thickness · angle"]
    end
    subgraph DECIDE ["Rules decide"]
        D["Checks every branch<br/>against the pruning rules"]
    end
    subgraph EXPLAIN ["AI explains"]
        E["Writes why to cut<br/>and where it says so"]
    end
    G[(University<br/>pruning guides)] -.-> D
    G -.-> E
    A --> B
    C --> D --> E --> P["Pruning plan on the photo<br/>🔴 Cut · 🟡 Be careful · 🟢 Keep"]
    P --> Y([User prunes the tree])
    Y --> V["Checks the after photo<br/>against the plan"]
```

**The main flow in plain words**

| # | What happens | Why it matters |
|---|---|---|
| 1 | The user picks the tree type and takes one photo of the bare tree. | No expert knowledge needed. The season comes from today's date. |
| 2 | **AI finds the tree** in the photo and separates it from the sky, the ground and the background. | Works on ordinary phone photos taken in a garden. |
| 3 | The app **measures every branch**: how long, how thick, at what angle it grows. | Turns the photo into numbers the rules can check. |
| 4 | **Rules taken from university pruning guides** decide for every branch: cut, be careful, or keep. | The decisions are predictable and traceable, not guessed by an AI. |
| 5 | Every decision gets a **plain-language explanation with its source** (guide and page). | The user understands why and can trust the plan. |
| 6 | The user sees the plan on their own photo. Every 🟡 comes with one simple check at the tree and what to do after it. | Even unclear cases end in a clear action. |
| 7 | After pruning, an **after photo is compared with the plan**. | The user knows whether the job was done right. |

Built-in safety: a warning appears when it's the wrong season to cut; never more than a third of the tree is removed in one year; and if the photo is too leafy or the background is too busy, the app asks for a better photo instead of guessing.

The dotted arrows are prepared once, before the app is used: the rules and explanation texts are written from the guides and reviewed by the team.

## Diagram

```mermaid
flowchart LR
    U([User]) --> S1["1 · Web App<br/>tree type, photo"]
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

## Backend flow

What happens inside after the user sends the photo. Rectangles are code, slanted boxes are the data passed on.

```mermaid
flowchart LR
    IN[/"User input<br/>tree type + photo"/] --> SF["Tree Finder AI<br/>SegFormer · tree_finder.py"]
    SF --> M[/"Tree mask<br/>+ leaf score"/]
    M --> MS["Branch detection<br/>+ quality check<br/>measure.py"]
    MS --> TP[/"TreeParts<br/>crown, trunk, limbs, branches"/]
    TP --> RU["Branch colouring<br/>rules.py"]
    PA[(parameters.py)] -.-> RU
    RU --> BD[/"Branch decisions<br/>colour, certainty, reason, cut mark"/]
    BD --> EX["Explanations<br/>explain.py"]
    KB[(knowledge.csv<br/>explanations.json)] --> EX
    EX --> PL["Interactive plan<br/>render.py"]
    IN --> TI["Season check<br/>timing.py"]
    FT[(fruit_trees_types.csv)] --> TI
    TI --> PL
    PL --> OUT[/"Web App<br/>coloured plan + warnings"/]
```

If the leaf score is too high or the quality check fails, the flow stops after the mask or `TreeParts` and the user gets a message instead of a plan (see *Photo decision tree*).

## Blocks

| Block | Does | AI? | Why | Code |
|---|---|---|---|---|
| Web App | Tree type (season from today's date, changeable for planning ahead), photo upload with photo tips, interactive plan (hover → certainty), original/plan toggle, walk-through, verdict | — | One local app on `localhost` | `app.py`, `render.py` (Plotly) |
| Fruit Tree Types | Supported tree types and their good pruning seasons, with source. A new tree type = one new row | — | Wrong season → full plan plus a big ⚠️ "cut in the right season" warning; colours unchanged | `data/fruit_trees_types.csv` |
| Tree Detection | Finds the tree in the photo and separates it from the background (mask), without any user input | ✅ segmentation | The user only uploads a photo | `photo_prep.py`, `tree_finder.py` |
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
| 1 | Web App + Fruit Tree Types | User picks the tree type and uploads a photo, following the photo tips. The app takes the season from today's date and runs the **photo decision tree** (leaves, season) |
| 2 | Tree Detection | AI finds the tree and separates it from the sky or background, automatically |
| 3 | Branch Measuring | Code turns the tree outline into branches with length, thickness, angles and roles, all relative to tree size. **Tilt:** "up" is the photo's vertical edge; if the lower trunk leans at most `MAX_TILT_CORRECTION_DEG` (5°), that is treated as phone tilt and subtracted from every angle; if it leans more, the tree itself leans, nothing is corrected and angle results get lower certainty. The photo is never rotated. **Quality check:** if the result doesn't look like a tree (no clear trunk, too few branches, tree cut off at the edge), the app asks for a better photo with specific tips instead of showing a plan |
| 4 | Branch Colouring | Rules check every branch and compute its **cut certainty** = the lowest of detection confidence, rule margin and view reliability. ≥ 75% → 🔴, 40–75% → 🟡, otherwise 🟢. Never auto-🔴 on trunk, leader or main limbs |
| 5 | Reason Writer | For each decision: the reviewed explanation (written by the LLM from the guide passages, checked by us) + branch details + guide name and page |
| 6 | Web App | Interactive coloured photo: **pointing at any branch shows its colour, rule and cut certainty** (e.g. "🔴 Cut · 95%", "🟢 Keep · 8%"). **Original / Plan button** switches between the plain photo and the coloured branches. Plus the branch list, the guided walk-through (all 🔴, then all 🟡 with Cut / Keep) and a fixed **dead-wood tip** with signs to look for |
| 7 | User | Prunes the whole tree in one go, then clicks "I'm done" |
| 8 | Result Checker | User uploads one "after" photo; it is detected and measured like steps 2–3 and compared with the plan |
| 9 | Web App | Verdict: ✅ Done · ⚠️ Partly done · ❌ Problems, each check with its source |

## Photo decision tree

Runs right after the photo is analysed. The **leaf score** (share of the tree crown covered by leaves) comes from the tree mask: green, dense pixels where branches with sky between them are expected.

```mermaid
flowchart TD
    A([Photo + tree type]) --> B{Leaf score}
    B -->|above LEAF_SHARE_MAX| C["🍃 Too leafy<br/>no plan · come back after leaf fall"]
    B -->|between| D["Partly leafy<br/>try anyway, less certain"]
    B -->|below LEAF_SHARE_BARE| E[Bare tree]
    D --> K{Clutter score}
    E --> K
    K -->|above CLUTTER_MAX| L["Busy background<br/>retake with the crown against the sky"]
    K -->|between| N["Some clutter<br/>try anyway, less certain"]
    K -->|below CLUTTER_CLEAN| F{Quality check}
    N --> F
    F -->|fails| G["Retake photo<br/>with specific tips"]
    F -->|passes| H{Right season<br/>for this tree?}
    H -->|yes| I[Plan: cut now]
    H -->|no| J["Plan + ⚠️ big warning<br/>cut in the right season"]
```

| Case | What the user gets |
|---|---|
| **Too leafy** (leaf score above `LEAF_SHARE_MAX`) | No plan. *"🍃 This tree still has leaves, so its branches can't be seen. Take the photo after the leaves have fallen."* Plus when to prune this tree type, from `fruit_trees_types.csv` |
| **Partly leafy** (between `LEAF_SHARE_BARE` and `LEAF_SHARE_MAX`) | We still try. Detection confidence is lowered (`PARTLY_LEAFY_CONFIDENCE`), so unclear branches become 🟡 with a check-and-act instruction. Banner: *"Some leaves hide branches; results are less certain."* |
| **Bare tree** | Normal plan |
| **Busy background** (clutter score above `CLUTTER_MAX`) | No plan. *"Another tree or a busy background is behind this tree. Step to the side so the crown is against the sky, and take the photo again."* |
| **Some clutter** (between `CLUTTER_CLEAN` and `CLUTTER_MAX`) | We still try. Branches near the busy area get lower confidence → 🟡 with check-and-act; branches clearly against the sky keep their colour. Banner: *"Busy background; some results are less certain."* |
| **Quality check fails** | *"Please retake the photo"* with the specific problem and the photo tips |
| **Right season** | Normal plan: 🟢 🟡 🔴, cut now |
| **Wrong season** | **The same full plan** with 🟢 🟡 🔴 and all instructions, plus a big warning on top and in every branch's hover: **"⚠️ Don't cut now! Do these cuts in February–March."** (months and source from `fruit_trees_types.csv`). Exception, shown in the warning: dead, broken or diseased wood and water sprouts can be removed any time (`nebraska_p2_water_sprouts`) |

**Clutter score** (0 = clean sky, 1 = hopeless) combines: crown much wider than normal for its height (`MAX_CROWN_WIDTH_RATIO`), a second trunk, and tree pixels not connected to our trunk (`MAX_DETACHED_SHARE`). Houses, fences, grass and hedges are already removed by the Tree Finder AI, which recognises them as their own classes.

Both leaf limits and both clutter limits are in `parameters.py`, so they can be changed quickly after testing on real photos. The season comes from today's date (`USE_TODAY_FOR_SEASON`); the user can change it when planning ahead, e.g. photographing a bare sweet cherry in winter to cut in August.

## The handover: `TreeParts`

`TreeParts` is the tree as data: **Tree → Parts** (crown, trunk, leader, main limbs, side branches, twigs), each with its measurements. It is built in two steps:

| Step | Input → output | What the output contains |
|---|---|---|
| **Tree Detection** (AI) | photo → **tree mask** + leaf score | A black/white image: which pixels are tree, which are background. No parts yet |
| **Branch Measuring** (code) | tree mask → **`TreeParts`** | Skeleton of the mask split at every fork → each piece gets a role (trunk = thickest from the bottom, leader = continues the trunk upward, main limbs = thick branches from the trunk, side branches, twigs) and relative measurements; plus the crown's outline and size |

Everything after Branch Measuring only reads `TreeParts`. Rules and app can be built on hand-written `TreeParts` files before detection works, and saved `TreeParts` files for the demo photos act as a hidden safety net for the live demo.

```python
class Branch(BaseModel):
    id: int
    role: Literal["trunk", "leader", "scaffold", "side", "twig"]
    parent_id: int | None
    points: list[tuple[int, int]]   # centre line, base → tip, in pixels: ONLY for drawing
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

class Crown(BaseModel):
    outline: list[tuple[int, int]]  # crown border, in pixels: ONLY for drawing
    width: float                    # relative to tree height
    centre_axis_x: float            # trunk axis, relative to image width
    leaf_score: float               # 0 = bare, 1 = full of leaves
    branch_count: int

class TreeParts(BaseModel):
    crown: Crown
    branches: list[Branch]          # trunk, leader, main limbs, side branches, twigs
    tree_height_px: int             # the unit all relative values are based on
    image_size: tuple[int, int]
    quality_ok: bool
    quality_issues: list[str]       # e.g. "tree cut off at the top", "no clear trunk"
```

**No pixel values in decisions.** Pixel coordinates exist only to draw lines on the photo. Every value the rules use is relative: lengths and distances as a share of tree height, thickness as a share of trunk thickness, angles in degrees. All parameters follow the same rule.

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

**Wrong season is not a yellow reason.** The plan keeps its colours and gets a big ⚠️ warning with the right time to cut (see *Photo decision tree*).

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

## Models

Every model is pre-trained and runs locally: **no training, no API keys, no internet at demo time.** Model names are set in `parameters.py`, so switching is one line.

| Part | Model | Size · speed (laptop CPU) | Used by | Why this one | Alternatives |
|---|---|---|---|---|---|
| **Tree Finder, plain sky** | No model: colour thresholding (OpenCV), "everything that isn't sky" | — · instant | `tree_finder.py` | Bare tree against the sky is the case the photo tips ask for | — |
| **Tree Finder, busier backgrounds** | **SegFormer-B2**, pre-trained on ADE20K (`nvidia/segformer-b2-finetuned-ade-512-512`) | ~110 MB · 1–3 s per photo | `tree_finder.py` | Labels every pixel with one of 150 classes, incl. **tree, sky, plant, building, house, wall, fence, grass, road, car, person**, so houses, fences and hedges drop out of the mask | **SegFormer-B0** (~15 MB, < 1 s) if B2 is too slow · **Mask2Former** (ADE20K) if masks are too rough |
| **Sentence Generator** | **Qwen2.5 7B Instruct** via Ollama (`qwen2.5:7b`) | ~4.7 GB · 2–10 s per text | `scripts/build_explanations.py` (once, before the demo) | Follows strict instructions, reliable JSON output, fast enough on a laptop | `llama3.1:8b` (similar) · `qwen2.5:3b` (weak laptop) · `qwen2.5:14b` (better texts; fine for a one-time offline run with ≥ 16 GB RAM) |

**Things to test first**
- **SegFormer on bare branches:** ADE20K trees mostly have leaves, so thin bare branches may be missed as "tree". Compare `SEGMENTATION_MASK = "tree"` with `"not_sky"` (often better for bare branches) and with thresholding on real photos.
- **LLM:** generate 3 explanations (water sprout, crossing, narrow fork): valid JSON, under ~10 s each, nothing that isn't in the passages, plain enough for a beginner.

**Licence:** NVIDIA's SegFormer weights are, as far as we know, for research / non-commercial use. Fine for the hackathon; check before any commercial use (switching is one line in `parameters.py`).

**Download before the demo (with internet):** `ollama pull qwen2.5:7b` (~4.7 GB); SegFormer downloads automatically on first run (~110 MB).

## Parameters

Every threshold is a named setting in **`pruneguide/parameters.py`**, with its source, for quick fixes without touching the rules.

| Parameter | Start value | Source |
|---|---|---|
| `MAX_PHOTO_SIDE` / `MIN_PHOTO_SIDE` | 1500 / 600 px (processing size only, never a decision value) | — |
| `ALLOWED_FORMATS` | JPEG, PNG, HEIF (iPhone), WEBP | — |
| `LEAF_SHARE_BARE` / `LEAF_SHARE_MAX` | 0.15 / 0.40 | tuned on test photos |
| `PARTLY_LEAFY_CONFIDENCE` / `CLUTTERED_CONFIDENCE` | 0.8 / 0.8 | tuned on test photos |
| `CLUTTER_CLEAN` / `CLUTTER_MAX` | 0.2 / 0.5 | tuned on test photos |
| `MAX_CROWN_WIDTH_RATIO` / `MAX_DETACHED_SHARE` | 1.5 / 0.15 | tuned on test photos |
| `MIN_BRANCHES`, `MIN_TREE_SHARE` / `MAX_TREE_SHARE`, `EDGE_MARGIN` | 5 · 0.10 / 0.90 · 0.02 | tuned on test photos |
| `MAX_TILT_CORRECTION_DEG` | 5 | tuned on test photos |
| `MAIN_LIMB_MIN_THICKNESS` / `TWIG_MAX_LENGTH` | 0.40 / 0.05 | tuned on test photos |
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
| `CUT_OFFSET_SHARE` | 0.03 | tuned on test photos |
| `MAX_YELLOWS_IN_WALKTHROUGH` | all | — |
| `SEGMENTATION_MODEL`, `SEGMENTATION_MASK`, `LLM_MODEL`, `LLM_TIMEOUT_S` | see *Models* | — |

Rule: **no pixel values in decisions.** Lengths and distances are shares of tree height, thickness is a share of trunk thickness, areas are shares of the photo or crown, angles are degrees. The only pixel numbers are the processing size of the photo and the coordinates used for drawing.

## Plan screen

How the user learns each branch's state and why, in three levels: **glance → point → click**.

```
┌──────────────────────────────────────────────────────────────────────────────┐
│ ⚠️ Don't cut now! Do these cuts in February–March.  (only in the wrong season) │
│ 🍃 Some leaves hide branches; results are less certain. (only if partly leafy) │
├──────────────────────────────────────────┬───────────────────────────────────┤
│  [ Original | Plan ]                      │  4 to cut · 3 be careful · 11 keep │
│                                           │                                   │
│        coloured photo                     │  🔴 CUT                            │
│        ⑦ 🔴   ⑫ 🔴                       │   ⑦ Water sprout            95 %   │
│        ⑨ 🟡 ?   ② 🟡 ⑂                   │   ⑫ Grows into the centre   88 %   │
│        ① 🟢 ...                           │  🟡 BE CAREFUL                     │
│        ✂ cut marks on red branches       │   ⑨ ? May cross ⑤           58 %   │
│                                           │   ② ⑂ Narrow fork           62 %   │
│  Legend: 🔴 cut · 🟡 be careful · 🟢 keep │  🟢 KEEP (11)  ▸ show              │
│  ? depth · ≈ borderline · 👁 unclear ·    │                                   │
│  ⏳ next year · ⚠ big cut · ⑂ narrow fork │  [▶ Start step by step] [⬇ PDF]   │
├──────────────────────────────────────────┴───────────────────────────────────┤
│ 🪵 Also remove dead, broken or diseased branches: blackened, sunken patches…  │
└──────────────────────────────────────────────────────────────────────────────┘
```

### Level 1: at a glance

| What | Tells the user |
|---|---|
| Line colour | The state: 🔴 cut · 🟡 be careful · 🟢 keep |
| Number next to each branch | Links the photo to the list, the panel and the PDF |
| Reason icon next to every 🟡 | Why it is yellow (? ≈ 👁 ⏳ ⚠ ⑂), explained in the legend |
| ✂ cut mark on 🔴 | Exactly where to cut |
| Summary | How much work there is |
| Banners | Season, leaves, background: anything that affects the whole plan |

### Level 2: point at a branch (hover / tap)

Short tooltip, inside the chart, no reload:

| Colour | Tooltip |
|---|---|
| 🔴 | **⑦ · Cut · 95 %** · Water sprout: shoot growing straight up. *Click for how to cut.* |
| 🟡 | **⑨ · Be careful · 58 % · ?** · Seems to cross ⑤; the photo can't show if they touch. *Click for what to check.* |
| 🟢 | **① · Keep · 8 %** · No pruning rule applies. |

### Level 3: click a branch (side panel)

The branch is highlighted on the photo, the others dimmed, and the panel shows everything:

> **⑦ 🔴 Cut · 95 %**
> **Why:** this shoot grows straight up from a main limb and shades the tree while bearing little fruit.
> **How to cut:** cut it off where it starts, just outside the raised ring at its base. Leave no stub.
> **Detail:** 4° from vertical, grows from branch ③
> *Sources: Nebraska EC1233 p.8 · PNW 400 p.3*

> **⑨ 🟡 Be careful · 58 % · ? Photo can't show depth**
> **Why yellow:** it seems to cross branch ⑤, but a photo can't show whether they really touch.
> **Check at the tree:** do the two branches touch or rub (worn bark)?
> → **Yes:** cut ⑨, the thinner one, at its base. **[Cut]**
> → **No:** keep both. **[Keep]**
> *Source: Nebraska EC1233 p.7*

The user's Cut / Keep answer is saved and updates the summary, the PDF and the Result Checker.

### Step by step

**▶ Start step by step** goes through all 🔴, then all 🟡, one branch at a time with the same panel content and **Next / Back**: the mode for standing at the tree, ideally on a phone.

### Rules for the texts

- **Never colour alone:** every state also has a word (Cut / Be careful / Keep), a number, and for 🟡 an icon (also helps colour-blind users).
- **Same words everywhere:** hover, panel, walk-through and PDF use the same texts (`texts.py` + reviewed explanations).
- **Every 🟡 ends in an action:** a check plus "yes → …, no → …", never just "be careful".

## Saved plan (PDF)

The user can download the plan as a PDF to use at the tree or later in the right season.

**Page 1:** tree type, date, season result (✅ good time or ⚠️ *"Don't cut now: do these cuts in February–March"*), the **bare photo and the coloured photo side by side**, legend and summary (*"4 to cut · 3 be careful · 11 keep"*).

**Page 2+:** one entry per branch, matched by its **number** on the photo: colour, cut certainty, why, how to cut, sources. Every 🟡 entry states **why it is yellow** and gives the **check at the tree → action** for each answer. Then the dead-wood tip, how to cut a big branch, and all sources.

**Reason icons** next to the number of every 🟡 branch, on the photo, in the hover and in the PDF legend:

| Icon | Yellow reason |
|---|---|
| **?** | Photo can't show depth (crossing, inward) |
| **≈** | Borderline: almost meets the rule |
| **👁** | Not sure from the photo |
| **⏳** | Too much this year: cut next year |
| **⚠** | Big cut on a main limb |
| **⑂** | Narrow fork |

Built by `report.py` with `fpdf2` (pure Python); the coloured photo for the PDF is drawn with Pillow, the same drawing as the app.

## Repository structure

```
U3V_hackathon/
├── main.py                    # the pipeline: runs every step in order, logs what happens where
├── app.py                     # Streamlit screens + session state; calls main.analyse_photo()
├── pruneguide/                # all app logic, plain Python
│   ├── parameters.py          # every parameter for quick fixes (thresholds, leaf limits, bands, models)
│   ├── models.py              # TreeParts, Branch, BranchDecision, Explanation, VerificationReport
│   ├── photo_prep.py          # step 2: open photo, fix rotation, resize
│   ├── tree_finder.py         # step 3: Tree Finder AI → tree mask + leaf score
│   ├── leaf_check.py          # step 4: bare / partly leafy / too leafy → go or stop
│   ├── measure.py             # step 5: mask → TreeParts (+ clutter score)
│   ├── photo_check.py         # step 6: clutter + quality → go or stop
│   ├── rules.py               # TreeParts → BranchDecision (certainty, yellow reasons, actions, one-third limit)
│   ├── timing.py              # tree type + today's season → right/wrong season from fruit_trees_types.csv
│   ├── retrieve.py            # guide passages from knowledge.csv by topic
│   ├── explain.py             # Reason Writer: passages + LLM (Ollama) + cache + fallback
│   ├── render.py              # Plotly figure: coloured branches, cut marks, reason icons, hover, Original/Plan button
│   ├── report.py              # PDF: bare + coloured photo, one entry per branch, sources
│   ├── texts.py               # fixed texts: yellow reasons, check → action, dead-wood tip, photo tips
│   └── verify.py              # Result Checker: before vs. after
├── data/
│   ├── knowledge.csv          # 81 guide passages (committed)
│   ├── fruit_trees_types.csv  # tree types + pruning seasons (committed)
│   ├── explanations.json      # reviewed explanation texts (committed)
│   └── _work/                 # guide PDFs, extracted pages, candidates (gitignored, local only)
├── demo/
│   ├── photos/                # test and demo photos
│   ├── treeparts/             # saved TreeParts for the demo photos (safety net)
│   └── reference/             # hand-coloured reference for the accuracy numbers
├── scripts/
│   ├── knowledge_base/        # 01_download … 07_verify + kb_common: builds data/knowledge.csv from the guides
│   ├── build_explanations.py  # generate the ~20 explanation texts for review
│   └── evaluate.py            # accuracy, angle consistency, certainty check
├── tests/                     # one test file per step + conftest.py (test photos, hand-made tree)
├── pytest.ini
├── docs/
│   ├── architecture_high_level.md
│   ├── adding_sources.md
│   └── rules.md               # one card per rule
├── logs/                      # one JSON per run (gitignored)
├── requirements.txt
├── README.md
└── .gitignore
```

- **One rule:** `app.py` only handles screens and state; `main.py` runs the steps; every decision lives in `pruneguide/`, so it can be tested without the UI.
- The 81 guide passages are read from `knowledge.csv` once at start; passages are found by topic.

### `main.py`: one pipeline, step by step

`main.py` runs every backend step in a fixed order, prints which step runs in which file, how long it took and what it produced, and stops with a clear reason when a check fails. The Streamlit app calls the same `analyse_photo()`, so the app and debugging always run identical code.

```
$ python main.py demo/photos/apple1.jpg --tree apple --pdf

PruneGuide · apple · 2026-11-28
  [ 1] Season check           timing.py        0.00s  autumn: wrong season, best January–March (winter) …
  [ 2] Prepare photo          photo_prep.py    0.05s  1500×2000 px
  [ 3] Find tree (AI)         tree_finder.py   1.80s  tree 41% of photo · leaf score 0.06
  [ 4] Leaf check             leaf_check.py    0.00s  bare
  [ 5] Detect branches        measure.py       0.60s  24 parts · clutter 0.12
  [ 6] Clutter + quality      photo_check.py   0.00s  ok
  [ 7] Colour branches        rules.py         0.01s  🔴 4 · 🟡 3 · 🟢 17
  [ 8] Explanations           explain.py       0.02s  7 with sources
  [ 9] Draw plan              render.py        0.20s  plan.png
  [10] Build PDF              report.py        0.40s  plan.pdf

Result: plan
  • ⚠️ Don't cut now! Best time to prune apple: January–March (winter) or …
Files: logs/20261128-1630/
```

(Example output. Steps not built yet raise `NotImplementedError`, so the run stops there with a traceback pointing at that file.)

- **Each run saves its intermediate results** in `logs/<timestamp>/`: `mask.png`, `tree_parts.json`, `decisions.json`, `plan.png`, `steps.json`. Any step can be inspected afterwards.
- **One straight sequence, no wrappers:** each step is one direct call to one file, and **no file is called twice** in a run (that is why loading the photo and finding the tree, and the leaf and quality checks, are separate files).
- **Stops are explicit:** too leafy, too cluttered or a failed quality check end the run with the user message.
- **Errors are not caught in `main.py`:** a failing step shows its traceback, pointing at the exact file and line. `app.py` catches errors to show a friendly message.
- `check_result()` does the same for the "after" photo: `photo_prep` → `tree_finder` → `measure` → `verify`, each once.
- `--date` pretends a different day, to test the season warning.

## Scripts

Every `.py` file in the project: what it does, how it is called, its inputs and outputs, its internal functions, which parameters it reads, and its tests. **✅ built and tested** · **🔧 stub** (agreed functions and description; raises `NotImplementedError` until built).

### Overview

| Step | File | Status | Called as | Input → output | Tests |
|---|---|---|---|---|---|
| — | `main.py` | ✅ | `python main.py photo --tree apple` · `analyse_photo()` | photo + tree type → `PlanResult` | `test_main.py` |
| 1 | `timing.py` | ✅ | `timing.check(tree, today)` | tree type + date → `SeasonResult` | `test_timing.py` |
| 2 | `photo_prep.py` | ✅ | `photo_prep.prepare(photo)` | file / bytes → (RGB image, log line) | `test_photo_prep.py` |
| 3 | `tree_finder.py` | 🔧 | `tree_finder.find_tree(image)` | image → `TreeMask` | `test_tree_finder.py` |
| 4 | `leaf_check.py` | ✅ | `leaf_check.check(leaf_score, season)` | leaf score → `PhotoVerdict` | `test_leaf_check.py` |
| 5 | `measure.py` | 🔧 | `measure.build_tree_parts(mask, image)` | `TreeMask` → `TreeParts` | `test_measure.py` |
| 6 | `photo_check.py` | ✅ | `photo_check.check(tree_parts)` | `TreeParts` → `PhotoVerdict` | `test_photo_check.py` |
| 7 | `rules.py` | 🔧 | `rules.colour_branches(parts, confidence)` | `TreeParts` → `list[BranchDecision]` | `test_rules.py` |
| 8 | `explain.py` | 🔧 | `explain.explain_all(decisions, parts)` | decisions → `list[Explanation]` | `test_explain.py` |
| 9 | `render.py` | 🔧 | `render.plan_image(image, parts, decisions)` | → coloured image (+ Plotly figure for the app) | `test_render.py` |
| 10 | `report.py` | 🔧 | `report.build_pdf(image, result, folder)` | → PDF path | `test_report.py` |
| after | `verify.py` | 🔧 | `verify.compare(before, decisions, after)` | → `VerificationReport` | `test_verify.py` |
| helper | `retrieve.py` | 🔧 | `retrieve.by_topic(topic, k)` (from `explain`, `verify`) | topic → passages + sources | `test_retrieve.py` |
| shared | `models.py` · `parameters.py` · `texts.py` | ✅ | imported | data types · numbers · fixed texts | `test_parameters.py`, `test_texts.py` |

### `main.py` ✅

| Function | Input → output | What it does |
|---|---|---|
| `analyse_photo(photo, tree_type, today=None, make_pdf=False)` | photo + tree type → `PlanResult` | Runs steps 1–10 in order, one direct call per step, no file called twice; stops after step 4 or 6 if the photo can't be used |
| `check_result(before, after_photo)` | plan + "after" photo → `VerificationReport` | Steps 2, 3, 5 once each, then `verify.compare()` |
| `log(step, name, file, started, summary)` | → one printed line | `[ 3] Find tree (AI)  tree_finder.py  1.80s  tree 41% of photo · leaf score 0.06` |
| `save(run_dir, name, data)` | → file in `logs/<timestamp>/` | PNG for images, JSON for data: `mask.png`, `tree_parts.json`, `decisions.json`, `explanations.json`, `plan.png` |
| `finish(result, status)` | → `PlanResult` | Prints the result and the user messages |

`PlanResult` holds: `status` (plan · too_leafy · too_cluttered · retake), `messages`, `season`, `mask`, `tree_parts`, `decisions`, `explanations`, `plan_image`, `pdf_path`, `run_dir`. Errors are **not** caught in `main.py`, so a failing step shows its traceback; `app.py` catches them.

### `pruneguide/models.py` ✅: the data passed between steps

| Class | Made by | Used by | Contains |
|---|---|---|---|
| `SeasonResult`, `PruningWindow` | `timing` | `leaf_check`, `report`, app | right season?, all good windows (months, notes, source, page), warning |
| `TreeMask` | `tree_finder` | `leaf_check`, `measure` | mask (True = tree), mask image, tree share, leaf score, method |
| `PhotoVerdict` | `leaf_check`, `photo_check` | `main`, `rules` | label, stop?, status, user message, confidence factor |
| `Branch`, `Crown`, `TreeParts` | `measure` | `photo_check`, `rules`, `explain`, `render`, `verify` | parts with relative length, thickness, angles, parent, role, confidence; crown; clutter; quality issues |
| `BranchDecision` | `rules` | `explain`, `render`, `report`, `verify` | colour, rule, topic, cut certainty, yellow reasons, proposed action, cut point, cut next year, user choice |
| `Explanation`, `Source` | `explain` | `render`, `report`, app | why, how, check, if yes, if no, detail, sources |
| `VerificationReport`, `ChecklistItem` | `verify` | app | verdict, checklist with sources, removed share |

### `pruneguide/parameters.py` ✅ and `pruneguide/texts.py` ✅

- **`parameters.py`:** every number (see *Parameters*), relative values only, each with its source or "tuned".
- **`texts.py`:** every fixed text the user sees: colour labels and icons; the six yellow reasons (icon, label, why, check at the tree → if yes / if no); crossing and inward checks; the big-branch method; the dead-wood tip; photo tips; leaf, clutter and retake messages; season messages. The same words are used in the app, hover, walk-through and PDF. A test makes sure no text ever says "ask an expert".

### Step 1 · `timing.py` ✅

| Function | Input → output | What it does |
|---|---|---|
| `load_windows()` | → `{tree: [PruningWindow]}` | Reads `fruit_trees_types.csv` once |
| `tree_types()` | → list | Tree types for the dropdown (every type with a row) |
| `season_of(day)` | date → season | From `SEASON_BY_MONTH` (northern hemisphere) |
| `check(tree_type, today)` | → `SeasonResult` | Right season if today's season matches any row; otherwise the ⚠️ warning with all good windows. Unknown tree → error listing the known ones |

### Step 2 · `photo_prep.py` ✅

`prepare(photo) → (image, info)` runs eight small functions in order. Any failure raises `PhotoError` with a message written for the user.

| # | Function | Input → output | Why |
|---|---|---|---|
| 1 | `_open()` | path or bytes → opened image | The command line gives a path, the app gives bytes. Fails clearly on empty, missing or non-image files |
| 2 | `_check_format()` | image → format | Only `ALLOWED_FORMATS`: JPEG, PNG, HEIF (iPhone, via `pillow-heif`), WEBP |
| 3 | `_make_upright()` | stored image → upright image | Phones store photos sideways with a "rotate" flag; without this every angle would be off by 90° |
| 4 | `_to_rgb()` | any colour mode → RGB | Transparent areas become white, never black, so they can't look like branches |
| 5 | `_strip_metadata()` | → same pixels, no hidden data | Removes the garden's GPS location, date and phone model |
| 6 | `_check_size()` | → passes or fails | Longer side below `MIN_PHOTO_SIDE` (600) → "upload the original photo, not a thumbnail" |
| 7 | `_shrink()` | → longer side ≤ `MAX_PHOTO_SIDE` (1500) | Speed and memory; same shape, every ratio and angle unchanged, never enlarged |
| 8 | `_describe()` | → log line | e.g. `4032×3024 HEIF → 1500×1125` |

All pixel coordinates later in the pipeline refer to this prepared image.

### Step 3 · `tree_finder.py` 🔧

`find_tree(image) → TreeMask`. Planned internal steps:

| Function | Input → output | What it does |
|---|---|---|
| `_segment(image)` | image → label per pixel | Thresholding for plain sky, or SegFormer (`SEGMENTATION_MODEL`); keeps "tree" or "not sky" (`SEGMENTATION_MASK`) |
| `_select_tree(mask)` | all tree pixels → our tree only | Keeps the largest shape connected to the trunk at the bottom; drops other trees, bushes, poles |
| `_leaf_score(image, mask)` | → 0–1 | Share of green, dense pixels in the crown, for the leaf check |
| return | `TreeMask` | mask, mask image (saved as `mask.png`), tree share of the photo, leaf score, method |

### Step 4 · `leaf_check.py` ✅

`check(leaf_score, season) → PhotoVerdict`: above `LEAF_SHARE_MAX` → **stop** ("come back after leaf fall", with this tree's months) · between the limits → **go**, confidence × `PARTLY_LEAFY_CONFIDENCE`, banner · below `LEAF_SHARE_BARE` → **go**.

### Step 5 · `measure.py` 🔧

`build_tree_parts(mask, image) → TreeParts`. Planned internal steps:

| Function | Input → output | What it does |
|---|---|---|
| `_skeleton(mask)` | mask → 1-pixel centre lines | `skimage.morphology.skeletonize` |
| `_split(skeleton)` | → pieces between forks and tips | One piece per branch (`skan`) |
| `_widths(mask)` | → width at every pixel | Distance transform; thickness of each piece at its base |
| `_find_trunk(pieces)` | → trunk | Thickest piece starting at the bottom; sets tree height (`tree_height_px`) and trunk thickness, the units for all ratios |
| `_tilt(trunk)` | → correction angle | Lower-trunk lean ≤ `MAX_TILT_CORRECTION_DEG` → phone tilt, subtracted from every angle; more → tree leans, no correction, lower confidence. The photo is never rotated |
| `_measure(piece)` | → length, thickness, angle, fork angle | All relative: share of tree height, share of trunk thickness, degrees |
| `_roles(pieces)` | → trunk · leader · scaffold · side · twig | Leader continues the trunk upward; scaffolds are thicker than `MAIN_LIMB_MIN_THICKNESS`; twigs shorter than `TWIG_MAX_LENGTH` |
| `_crown(mask)` | → `Crown` | Outline, width, trunk axis, leaf score, branch count |
| `_clutter(mask, pieces)` | → clutter score | Crown too wide (`MAX_CROWN_WIDTH_RATIO`), second trunk, pixels not connected to our trunk (`MAX_DETACHED_SHARE`) |
| `_quality(mask, pieces)` | → issues | no trunk · tree too small / too big · touches the edge |

### Step 6 · `photo_check.py` ✅

`check(tree_parts) → PhotoVerdict`: clutter above `CLUTTER_MAX` → **stop** (busy background) · quality issues or fewer than `MIN_BRANCHES` → **stop** (retake, problem named in plain words) · some clutter → **go**, confidence × `CLUTTERED_CONFIDENCE` · otherwise **go**.

### Step 7 · `rules.py` 🔧

`colour_branches(parts, confidence_factor) → list[BranchDecision]`, one per branch. Exact spec: `docs/rules.md` (to write). Planned stages:

| Stage | What it does |
|---|---|
| `_structure()` | Marks trunk, leader and main limbs: never automatically 🔴 (`PROTECT_MAIN_LIMBS`) |
| `_branch_rules()` | Water sprout (`WATER_SPROUT_MAX_DEG`) · grows into the centre (`INWARD_MIN_SHARE`) · hanging (`HANGING_MIN_DEG`) · narrow fork (`NARROW_FORK_DEG`) |
| `_pair_rules()` | Crossing branches: the thinner one, 🟡 "?" unless obvious (`CROSSING_DEFAULT`) |
| `_borderline()` | Inside a rule's band → 🟡 ≈ with a proposed action from the surroundings (crowded, free space, touching, shades below, thin, centre crowded) |
| `_certainty()` | Lowest of detection confidence (× photo confidence factor), rule margin, view reliability |
| `_colour()` | ≥ `RED_FROM` 🔴 · ≥ `YELLOW_FROM` 🟡 · else 🟢; yellow reasons and icons |
| `_one_third_limit()` | Keeps the most certain 🔴 within `MAX_REMOVAL_SHARE` and `MAX_LARGE_CUTS`; the rest → 🟡 ⏳ "cut next year" |
| `_cut_points()` | ✂ mark just outside the fork, `CUT_OFFSET_SHARE` along the branch |

### Step 8 · `explain.py` 🔧 and `retrieve.py` 🔧

| Function | Input → output | What it does |
|---|---|---|
| `retrieve.by_topic(topic, k=3)` | topic → up to 3 (`Source`, text) | Passages from `knowledge.csv` with that topic |
| `explain.explain_all(decisions, parts)` | → one `Explanation` per 🔴 / 🟡 | Reviewed text for (rule, reason) from `data/explanations.json` (or `texts.py` until it exists) · branch details from `TreeParts` ("4° from vertical, grows from ③") · check → if yes / if no from `texts.py` · sources from `retrieve.by_topic()`. Green: fixed "Keep · no rule applies" |

### Step 9 · `render.py` 🔧

| Function | Output | Draws |
|---|---|---|
| `plan_image(image, parts, decisions)` | Pillow image (logs, PDF) | Coloured lines with dark outline, numbers, reason icons on 🟡, ✂ cut marks, legend |
| `plan_figure(image, parts, decisions, explanations)` | Plotly figure (app) | The same, plus hover text (colour, %, why, proposed action) and the Original / Plan button inside the chart |

### Step 10 · `report.py` 🔧

`build_pdf(image, result, folder) → path` with `fpdf2`. Page 1: tree type, date, season result, bare and coloured photo side by side, summary. Page 2+: one entry per numbered branch (why, why yellow, check → action, how to cut, sources), dead-wood tip, big-branch method, all sources.

### Result Checker · `verify.py` 🔧

`compare(before, decisions, after) → VerificationReport`. Planned: align the "after" photo by the trunk → match branches → checks: every 🔴 gone · every 🟢 still there · 🟡 answers followed · not more than one-third removed → verdict DONE · PARTIAL · PROBLEMS.

### `scripts/knowledge_base/` ✅

Builds `data/knowledge.csv` from the guide PDFs (details: `docs/adding_sources.md`):

| Script | Does |
|---|---|
| `01_download.py` | Downloads the PDFs (falls back to `curl`); lists sources to save by hand |
| `02_extract.py` | Raw text per page → `data/_work/pages/` |
| `03_clean.py` | Removes headers, footers, page numbers, broken words; rebuilds paragraphs |
| `04_candidates.py` | Candidate passages of 40–250 words with topic and timing hints |
| (05) | Review by a person or agent: keep, topic, trim |
| `06_build_knowledge.py` | Writes `knowledge.csv` with stable ids |
| `07_verify.py` | Checks every passage really appears on its page; prints coverage |
| `kb_common.py` | Shared settings: sources, topics, paths |

### Planned scripts 🔧

| Script | Does |
|---|---|
| `scripts/build_explanations.py` | For each rule × reason: passages by topic → prompt → `qwen2.5:7b` (JSON, temperature 0) → `data/explanations.json` for the team to review |
| `scripts/evaluate.py` | Runs the pipeline on the test photos: agreement with the hand-coloured reference, consistency across angles, whether "90 % sure" is right ~90 % of the time |

### `tests/` ✅

`pytest` from the project folder. **46 passing tests** for the built parts and **36 spec tests** for the steps not built yet: those are marked as expected failures (`x`), describe what the step must do, and turn green by themselves once it is built.

| File | Kind | Checks |
|---|---|---|
| `conftest.py` | helpers | Generated test photos (bare tree against the sky, leafy tree), a **hand-made `TreeParts`** with one example for every rule, the "not built yet" marker |
| `test_photo_prep.py` | real | Upright, shrink with same shape, small kept, metadata removed, RGB, transparent → white, HEIC, bytes = file, clear messages for tiny / text / GIF / missing / empty |
| `test_timing.py` | real | Right / wrong season, warning months, cherry in summer, unknown tree, month → season |
| `test_leaf_check.py`, `test_photo_check.py` | real | Go · go with lower confidence · stop, with the right messages |
| `test_parameters.py`, `test_texts.py`, `test_data.py` | real | Shares between 0 and 1, limits in order, guide limits; every yellow reason has icon / check / both actions, no "expert"; data files complete |
| `test_main.py` | real + spec | Runs until the first unbuilt step · full run returns a plan · wrong season still gives a plan with the warning |
| `test_tree_finder.py` | spec | Trunk is tree, sky isn't; leaf score low when bare, high when leafy |
| `test_measure.py` | spec | One trunk, relative values, angles from vertical, small tilt corrected, same ratios on a bigger photo |
| `test_rules.py` | spec | Water sprout 🔴 with cut mark · hanging 🔴 · thinner crossing 🟡 ? · narrow fork 🟡 · 19° 🟡 borderline with action · plain 🟢 · trunk / leader / limbs never 🔴 · one-third limit · lower photo confidence → lower certainty |
| `test_retrieve.py`, `test_explain.py` | spec | Passages with source and page; 🔴 has how to cut, 🟡 has check + both actions, no "expert" |
| `test_render.py`, `test_report.py`, `test_verify.py` | spec | Plan image size, valid PDF, DONE / PARTIAL / PROBLEMS |

## Frontend communication

### The pieces

| Piece | Runs where | Talks to |
|---|---|---|
| **Browser** | User's browser at `localhost:8501` (or the laptop's address on the same Wi-Fi for a phone) | Streamlit server, over a websocket that Streamlit manages |
| **Streamlit server** | One Python process running `app.py` | Browser · `pruneguide/` functions (normal Python calls) |
| **Pipeline** (`pruneguide/`) | Same Python process | Segmentation model in memory · Ollama over HTTP (explanation build only) |
| **Ollama** | Separate local server at `localhost:11434` | Pipeline only |

No custom API is needed: Streamlit handles browser ↔ Python, and the only HTTP call we make ourselves is to Ollama.

### How Streamlit works

- **Every user action reruns `app.py` from top to bottom.** A button that was clicked returns `True` on that rerun.
- **`st.session_state` is the app's memory** between reruns. Results are stored there and read back, never recomputed on a simple click.
- **Slow things load once:** `@st.cache_resource` for the segmentation model, the guide passages and the explanation texts.
- **Per-photo results are cached by the photo's hash** (`@st.cache_data`), so the same photo is never analysed twice.

### Screens and what is stored

| Screen | Shows | Stored in `session_state` |
|---|---|---|
| 1 · Input | Tree type, season (from today, changeable), photo tips, upload; leaf / retake messages | `tree_type`, `season`, `photo` |
| 2 · Plan | Interactive coloured photo, summary, branch list, dead-wood tip, **Download PDF** | `tree_parts`, `decisions`, `explanations` |
| 3 · Walk-through | One branch at a time: why, check → action, how to cut, source; Cut / Keep for 🟡 | `step_index`, `choices` |
| 4 · Check | "After" photo upload, verdict and checklist | `after_parts`, `report` |

`screen` (1–4) in `session_state` decides which screen is drawn on each rerun.

### What happens on each action

| User action | Rerun? | What runs | What the user sees |
|---|---|---|---|
| Picks tree type (or changes the season) | yes | `timing.py` lookup | ✅ good time, or the right months for this tree |
| Uploads photo | yes | `main.analyse_photo()`: steps 1–6 (spinner, ~2–6 s) | Leaf / clutter / retake message, or continue |
| Clicks **Make plan** | yes | `main.analyse_photo()`: steps 7–9 (rules, saved explanations, plan) | Coloured plan |
| **Points at a branch** | **no** | nothing: tooltip is inside the Plotly chart | Colour, cut certainty, why, proposed action |
| **Original / Plan button** | **no** | nothing: the chart hides/shows the branch lines itself | Plain photo ↔ coloured branches |
| Clicks a branch | yes | read from `session_state` (Plotly selection event) | Branch details opened in the side panel |
| Walk-through Next / Back, Cut / Keep | yes | read / write `session_state` | Next branch, updated summary |
| Clicks **Download PDF** | yes | `report.py` builds the PDF from `session_state` | PDF download |
| Clicks **I'm done** → uploads "after" photo | yes | `main.check_result()`: `photo_prep` → `tree_finder` → `measure` → `verify` | Verdict with checklist |

Hover and the Original/Plan button run **entirely in the browser**, so they are instant.

### Errors the user can see

| Situation | Shown |
|---|---|
| Photo not usable (quality check) | Which problem (e.g. "tree cut off at the top") and the photo tips |
| Ollama slow or not running | Saved explanation texts, or a template sentence from the passage; never an error |
| Unsupported file or empty upload | Short message under the upload field |

## Next steps

### Done

- [x] Architecture, knowledge base (`knowledge.csv`, `fruit_trees_types.csv`) and the knowledge-base scripts, on GitHub
- [x] `main.py` pipeline, `models.py`, `parameters.py`, `texts.py`
- [x] Steps 1, 2, 4, 6 built and tested: `timing.py`, `photo_prep.py`, `leaf_check.py`, `photo_check.py`
- [x] `tests/`: real tests for the built steps, spec tests for the rest (see *Scripts → tests*)

### Now

- [ ] Spot-check `data/fruit_trees_types.csv` (all 11 rows) and 5–10 rows of `data/knowledge.csv` against the PDFs
- [ ] Take 5–10 leafless tree photos: plain sky, whole tree, one tree from 3–4 angles, plus one simulated "after" photo
- [ ] `ollama pull qwen2.5:7b` and check its speed on the demo laptop

### Build (each step is done when its spec tests in `tests/` pass)

- [ ] `tree_finder.py` (step 3): thresholding vs. SegFormer ("tree" and "not sky") on real photos → pick the method
- [ ] `measure.py` (step 5): mask → skeleton → `TreeParts` with roles, ratios, tilt correction, crown, clutter
- [ ] `docs/rules.md` (one card per rule) → `rules.py` (step 7)
- [ ] `retrieve.py` + `explain.py` (step 8); `scripts/build_explanations.py` → review → `data/explanations.json`
- [ ] `render.py` (step 9): coloured image + Plotly overlay with hover, reason icons, Original / Plan button
- [ ] `report.py` (step 10): the PDF
- [ ] App (`app.py` or the HTML frontend, to be agreed with Denys): screens, walk-through, dead-wood tip
- [ ] Connect: real photo → plan, end to end

### Finish

- [ ] `verify.py` + Result Checker screen
- [ ] Colour 2–3 photos by hand (reference); `scripts/evaluate.py`: accuracy, angle consistency, certainty check; tune parameters
- [ ] Save `TreeParts` for the demo photos (safety net)
- [ ] Slides, demo rehearsal, backup video

## Risks

| Risk | Fallback |
|---|---|
| Detection fails on a user's photo | Quality check → "please retake" with specific tips (plain sky, whole tree, level phone) |
| Detection struggles during the live demo | Hidden saved `TreeParts`s for the demo photos |
| Different photo angles give different results | Photo tips, normalising by trunk, depth-dependent rules → 🟡 |
| Local LLM slow or unavailable | Pre-generated, team-checked explanations + template sentence from the passage |

"""Step 04 — Turn cleaned paragraphs into candidate passages for review.

Usage:
    python scripts/04_candidates.py

What it does:
  - merges short paragraphs of the same section and page until a passage has ≥ 40 words
  - splits passages over 250 words at sentence boundaries (~150 words each)
  - suggests topics from keywords (only a hint) and flags text that mentions timing

Output: data/_work/candidates.csv (regenerated every run).
On the first run it is also copied to data/_work/reviewed.csv, the file the reviewer
(agent or human) edits in step 05. reviewed.csv is never overwritten.
"""
import csv
import json
import re
import shutil
import sys

from kb_common import (CANDIDATE_COLUMNS, CANDIDATES_CSV, CLEAN_DIR, REVIEWED_CSV, SOURCES,
                       TIMING_PATTERN, TOPIC_KEYWORDS, word_count)

MIN_WORDS, MAX_WORDS, TARGET_WORDS = 40, 250, 150
SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z\"(])")


def split_long(text: str) -> list[str]:
    if word_count(text) <= MAX_WORDS:
        return [text]
    parts, current = [], []
    for sentence in SENTENCE_END.split(text):
        current.append(sentence)
        if word_count(" ".join(current)) >= TARGET_WORDS:
            parts.append(" ".join(current))
            current = []
    if current:
        parts.append(" ".join(current))
    return parts


def suggest_topics(text: str) -> str:
    low = text.lower()
    scores = {t: sum(low.count(k) for k in kws) for t, kws in TOPIC_KEYWORDS.items()}
    best = sorted((s, t) for t, s in scores.items() if s > 0)[::-1][:2]
    return "|".join(t for _, t in best)


def main() -> None:
    files = sorted(CLEAN_DIR.glob("*.json"))
    if not files:
        sys.exit("No files in data/_work/clean/. Run 03_clean.py first.")
    rows = []
    for f in files:
        key = f.stem
        src = SOURCES.get(key)
        if not src:
            print(f"[skip]  {key}: not in kb_common.SOURCES")
            continue
        n = 0
        for page, paras in sorted(json.loads(f.read_text(encoding="utf-8")).items(), key=lambda x: int(x[0])):
            buffer, section = [], None

            def emit():
                nonlocal n
                for text in split_long(" ".join(buffer)):
                    n += 1
                    rows.append({
                        "cand_id": f"{key}_p{page}_c{n:03d}", "key": key, "source": src["source"],
                        "url": src["url"], "page": page, "section": section or "",
                        "words": word_count(text), "suggested_topics": suggest_topics(text),
                        "timing_hint": "yes" if TIMING_PATTERN.search(text) else "",
                        "text": text, "keep": "", "topic": "", "notes": "",
                    })
                buffer.clear()

            for para in paras:
                if buffer and para["section"] != section:
                    emit()
                buffer.append(para["text"])
                section = para["section"]
                if word_count(" ".join(buffer)) >= MIN_WORDS:
                    emit()
            if buffer:
                emit()
        print(f"[ok]    {key}: {n} candidates")

    with CANDIDATES_CSV.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=CANDIDATE_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"\n{len(rows)} candidates → {CANDIDATES_CSV.relative_to(CANDIDATES_CSV.parents[2])}")

    if REVIEWED_CSV.exists():
        print(f"reviewed.csv already exists and was NOT changed. Copy new rows over from candidates.csv by hand.")
    else:
        shutil.copy(CANDIDATES_CSV, REVIEWED_CSV)
        print(f"Copied to {REVIEWED_CSV.relative_to(REVIEWED_CSV.parents[2])}. Review that file next (step 05).")


if __name__ == "__main__":
    main()

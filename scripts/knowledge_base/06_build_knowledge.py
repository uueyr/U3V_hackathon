"""Step 06 — Build data/knowledge.csv from the reviewed candidates.

Usage:
    python scripts/06_build_knowledge.py

Takes every row of data/_work/reviewed.csv with keep = yes, checks its topic, gives it
a stable id and writes data/knowledge.csv (id, topic, source, url, page, text).

IDs: <key>_p<page>_<topic>, plus _fig for figure descriptions and _2, _3 for repeats.
If knowledge.csv already exists, rows with the same source, page and text keep their
old id, and old ids are never reused for different text.
"""
import csv
import re
import sys

from kb_common import KNOWLEDGE_COLUMNS, KNOWLEDGE_CSV, REVIEWED_CSV, SOURCES, TOPICS, match_key

YES = {"yes", "y", "1", "true", "x"}


def existing_ids() -> tuple[dict, set]:
    by_content, all_ids = {}, set()
    if KNOWLEDGE_CSV.exists():
        with KNOWLEDGE_CSV.open(encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                key = row["id"].split("_p")[0]
                # only trust ids that match their own topic (guards against an older bug)
                if row["id"].startswith(f"{key}_p{row['page']}_{row['topic']}"):
                    by_content[(key, str(row["page"]), row["topic"], match_key(row["text"]))] = row["id"]
                all_ids.add(row["id"])
    return by_content, all_ids


def main() -> None:
    if not REVIEWED_CSV.exists():
        sys.exit("No data/_work/reviewed.csv. Run 04_candidates.py and review it first (step 05).")
    by_content, used = existing_ids()   # used: every id ever written, so new ids never reuse old ones
    assigned: set[str] = set()          # ids given out in this run
    out, errors = [], []

    with REVIEWED_CSV.open(encoding="utf-8") as fh:
        for line_no, row in enumerate(csv.DictReader(fh), start=2):
            if (row.get("keep") or "").strip().lower() not in YES:
                continue
            key, page = row["key"].strip(), str(row["page"]).strip()
            topic = (row.get("topic") or "").strip()
            text = " ".join((row.get("text") or "").split())
            where = f"reviewed.csv line {line_no} ({row.get('cand_id', '?')})"
            if key not in SOURCES:
                errors.append(f"{where}: unknown source key '{key}'")
                continue
            if topic not in TOPICS:
                errors.append(f"{where}: topic '{topic}' is not in the topic list")
                continue
            if not re.fullmatch(r"\d+", page):
                errors.append(f"{where}: page '{page}' is not a number")
                continue
            if not text:
                errors.append(f"{where}: empty text")
                continue

            row_id = by_content.get((key, page, topic, match_key(text)))
            if not row_id or row_id in assigned:
                base = f"{key}_p{page}_{topic}" + ("_fig" if text.startswith("[Figure]") else "")
                row_id, n = base, 2
                while row_id in used:
                    row_id, n = f"{base}_{n}", n + 1
            used.add(row_id)
            assigned.add(row_id)
            out.append({"id": row_id, "topic": topic, "source": SOURCES[key]["source"],
                        "url": SOURCES[key]["url"], "page": page, "text": text})

    if errors:
        print("Not written. Fix these rows in reviewed.csv:")
        print("\n".join(f"  - {e}" for e in errors))
        sys.exit(1)

    out.sort(key=lambda r: (r["id"].split("_p")[0], int(r["page"]), r["id"]))
    with KNOWLEDGE_CSV.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=KNOWLEDGE_COLUMNS, quoting=csv.QUOTE_MINIMAL)
        writer.writeheader()
        writer.writerows(out)
    print(f"[ok]    {len(out)} passages → data/knowledge.csv. Run 07_verify.py next.")


if __name__ == "__main__":
    main()

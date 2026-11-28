"""Step 07 — Verify data/knowledge.csv and data/fruit_trees_types.csv, and print coverage.

Usage:
    python scripts/07_verify.py

Exit code 0 = everything passed, 1 = at least one failure. Nothing is committed while
this fails. Text checks need data/_work/pages/<key>.json from step 02.
"""
import csv
import json
import re
import sys
from collections import defaultdict

from kb_common import (FRUIT_GROUPS, KNOWLEDGE_COLUMNS, KNOWLEDGE_CSV, PAGES_DIR, RULE_TOPICS, SEASONS,
                       SOURCES, TIMING_COLUMNS, TIMING_CSV, TOPICS, text_on_page)

failures: list[str] = []
_pages_cache: dict[str, dict | None] = {}


def fail(msg: str) -> None:
    failures.append(msg)


def pages_for(key: str) -> dict | None:
    if key not in _pages_cache:
        f = PAGES_DIR / f"{key}.json"
        _pages_cache[key] = json.loads(f.read_text(encoding="utf-8")) if f.exists() else None
    return _pages_cache[key]


def read_csv(path, columns) -> list[dict] | None:
    try:
        with path.open(encoding="utf-8", newline="") as fh:
            reader = csv.DictReader(fh)
            if reader.fieldnames != columns:
                fail(f"{path.name}: header must be exactly {','.join(columns)} (got {reader.fieldnames})")
                return None
            return list(reader)
    except UnicodeDecodeError:
        fail(f"{path.name}: not UTF-8. In Excel use 'CSV UTF-8', or edit in Google Sheets")
        return None


def check_knowledge() -> dict:
    coverage = defaultdict(set)
    counts = defaultdict(int)
    if not KNOWLEDGE_CSV.exists():
        fail("data/knowledge.csv does not exist. Run 06_build_knowledge.py")
        return {}
    rows = read_csv(KNOWLEDGE_CSV, KNOWLEDGE_COLUMNS)
    if rows is None:
        return {}
    seen = set()
    for i, r in enumerate(rows, start=2):
        rid = r["id"].strip()
        where = f"knowledge.csv line {i} ({rid or 'no id'})"
        if any(not (r[c] or "").strip() for c in KNOWLEDGE_COLUMNS):
            fail(f"{where}: empty cell")
            continue
        if rid in seen:
            fail(f"{where}: duplicate id")
        seen.add(rid)
        m = re.fullmatch(r"([a-z0-9]+)_p(\d+)_(.+)", rid)
        if not m:
            fail(f"{where}: id must look like <key>_p<page>_<topic>")
            continue
        key, id_page, rest = m.groups()
        if key not in SOURCES:
            fail(f"{where}: source key '{key}' not in kb_common.SOURCES")
            continue
        if r["topic"] not in TOPICS:
            fail(f"{where}: topic '{r['topic']}' not in the topic list")
        elif not rest.startswith(r["topic"]):
            fail(f"{where}: id does not match topic '{r['topic']}'")
        if r["source"] != SOURCES[key]["source"] or r["url"] != SOURCES[key]["url"]:
            fail(f"{where}: source/url differ from kb_common.SOURCES['{key}']")
        if r["page"] != id_page:
            fail(f"{where}: page column ({r['page']}) differs from id ({id_page})")

        if r["text"].startswith("[Figure]"):
            pass  # figure descriptions can't be matched; a human checks them
        else:
            pages = pages_for(key)
            if pages is None:
                fail(f"{where}: can't check text, data/_work/pages/{key}.json missing (run 02_extract.py)")
            elif r["page"] not in pages:
                fail(f"{where}: page {r['page']} does not exist in {key}")
            elif not text_on_page(r["text"], pages[r["page"]]):
                fail(f"{where}: text NOT found on page {r['page']} of {key} (invented, changed or wrong page?)")
        counts[r["topic"]] += 1
        coverage[r["topic"]].add(key)

    print(f"\nknowledge.csv: {len(rows)} passages from {len({r['id'].split('_p')[0] for r in rows})} sources\n")
    print(f"  {'topic':<22}{'rows':>5}  sources")
    for topic in TOPICS:
        flag = "  ⚠️ needed by a rule" if topic in RULE_TOPICS and counts[topic] == 0 else ""
        print(f"  {topic:<22}{counts[topic]:>5}  {', '.join(sorted(coverage[topic])) or '—'}{flag}")
    return counts


def check_timing() -> None:
    if not TIMING_CSV.exists():
        print("\nfruit_trees_types.csv: not created yet (skipped)")
        return
    rows = read_csv(TIMING_CSV, TIMING_COLUMNS)
    if rows is None:
        return
    seasons = defaultdict(list)
    for i, r in enumerate(rows, start=2):
        where = f"fruit_trees_types.csv line {i} ({r.get('species', '?')})"
        for col in ("species", "fruit_group", "season", "months", "source", "url", "page"):
            if not (r[col] or "").strip():
                fail(f"{where}: '{col}' is empty")
        if r["season"] not in SEASONS:
            fail(f"{where}: season '{r['season']}' must be one of {', '.join(SEASONS)}")
        group = FRUIT_GROUPS.get(r["fruit_group"])
        if group is None:
            fail(f"{where}: fruit_group '{r['fruit_group']}' must be one of {', '.join(FRUIT_GROUPS)}")
        elif r["species"] not in group:
            fail(f"{where}: '{r['species']}' is not in fruit group '{r['fruit_group']}'")
        if not re.fullmatch(r"\d+", (r["page"] or "").strip()):
            fail(f"{where}: page must be a number")
        seasons[r["species"]].append(r["season"])
    print(f"\nfruit_trees_types.csv: {len(rows)} rows")
    for species, s in sorted(seasons.items()):
        print(f"  {species:<10} good seasons: {', '.join(s)}")


def main() -> None:
    check_knowledge()
    check_timing()
    if failures:
        print(f"\n❌ {len(failures)} failure(s):")
        print("\n".join(f"  - {f}" for f in failures))
        sys.exit(1)
    print("\n✅ All checks passed")


if __name__ == "__main__":
    main()

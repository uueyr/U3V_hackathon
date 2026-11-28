"""Step 03 — Clean the raw page text and rebuild paragraphs.

Usage:
    python scripts/03_clean.py               # every file in data/_work/pages/
    python scripts/03_clean.py psu

What it does, per source:
  1. fixes PDF ligatures and invisible characters (ﬁ → fi, soft hyphens)
  2. removes lines repeated on many pages (headers/footers) and page-number lines
  3. rejoins words split across lines (prun-\\ning → pruning)
  4. rebuilds paragraphs from the line-wrapped text and detects headings

Output: data/_work/clean/<key>.json → {"1": [{"section": "...", "text": "..."}, ...], ...}
Cleaning never changes wording; it only removes layout noise.
"""
import json
import re
import statistics
import sys
from collections import Counter

from kb_common import CLEAN_DIR, PAGES_DIR, fix_chars

BULLET = re.compile(r"^([•▪●◦‣\-–*]|\(?\d{1,2}[.)])\s+")
PAGE_NUMBER = re.compile(r"^(page\s*)?\d{1,3}(\s*(of|/)\s*\d{1,3})?$", re.I)
ENDS_SENTENCE = re.compile(r"[.!?:;)\"”]$")


def repeated_lines(pages: dict[str, str]) -> set[str]:
    """Lines (with digits masked) that appear on at least half the pages: headers/footers."""
    if len(pages) < 3:
        return set()
    counts = Counter()
    for text in pages.values():
        counts.update({re.sub(r"\d+", "#", l.strip()) for l in text.splitlines() if l.strip()})
    limit = max(3, len(pages) * 0.5)
    return {line for line, c in counts.items() if c >= limit}


def is_heading(line: str, prev_ended: bool, next_line: str, typical: float) -> bool:
    """Short, unpunctuated line after a finished sentence, NOT continued in lowercase
    on the next line (that would be the first line of a wrapped paragraph)."""
    words = line.split()
    continues = bool(next_line) and next_line[:1].islower()
    return (prev_ended and not continues and 1 <= len(words) <= 10
            and len(line) < min(70, 0.7 * typical)
            and line[0].isupper() and not ENDS_SENTENCE.search(line))


def paragraphs(text: str, noise: set[str]) -> list[dict]:
    lines = []
    for raw in text.splitlines():
        line = re.sub(r"\s+", " ", raw).strip()  # tabs and repeated spaces → one space
        if line and (PAGE_NUMBER.match(line) or re.sub(r"\d+", "#", line) in noise):
            continue
        lines.append(line)
    # Drop caps: a lone capital letter followed by a lowercase line ("M" + "any growers…")
    for i in range(len(lines) - 1):
        if len(lines[i]) == 1 and lines[i].isupper() and lines[i + 1][:1].islower():
            lines[i + 1] = lines[i] + lines[i + 1]
            lines[i] = ""
    lengths = [len(l) for l in lines if len(l) > 20]
    typical = statistics.median(lengths) if lengths else 80

    result, current, section = [], [], ""

    def flush():
        if current:
            result.append({"section": section, "text": " ".join(current).strip()})
            current.clear()

    prev = ""
    for i, line in enumerate(lines):
        if not line:
            flush()
            prev = ""
            continue
        next_line = next((l for l in lines[i + 1:] if l), "")
        prev_ended = (not prev) or bool(ENDS_SENTENCE.search(prev))
        if is_heading(line, prev_ended, next_line, typical):
            flush()
            section = line
            prev = line + "."  # a heading ends a block
            continue
        new_para = BULLET.match(line) or (prev and ENDS_SENTENCE.search(prev) and len(prev) < 0.75 * typical)
        if new_para:
            flush()
        if current and current[-1].endswith("-") and line[:1].islower():
            current[-1] = current[-1][:-1] + line  # rejoin hyphenated word
        else:
            current.append(line)
        prev = line
    flush()
    return [p for p in result if p["text"]]


def main(keys: list[str]) -> None:
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    files = sorted(PAGES_DIR.glob("*.json"))
    if not files:
        sys.exit("No files in data/_work/pages/. Run 02_extract.py first.")
    for f in files:
        key = f.stem
        if keys and key not in keys:
            continue
        pages = {p: fix_chars(t) for p, t in json.loads(f.read_text(encoding="utf-8")).items()}
        noise = repeated_lines(pages)
        cleaned = {p: paragraphs(t, noise) for p, t in pages.items()}
        out = CLEAN_DIR / f"{key}.json"
        out.write_text(json.dumps(cleaned, ensure_ascii=False, indent=2), encoding="utf-8")
        n = sum(len(v) for v in cleaned.values())
        print(f"[ok]    {key}: {n} paragraphs, {len(noise)} header/footer lines removed → {out.name}")


if __name__ == "__main__":
    main(sys.argv[1:])

"""Step 02 — Extract raw text page by page.

Usage:
    python scripts/02_extract.py             # every PDF in data/_work/pdf/
    python scripts/02_extract.py psu         # only these keys

Output: data/_work/pages/<key>.json  →  {"1": "raw text of page 1", "2": ...}
Page numbers are the PDF page index starting at 1. This file is the reference that
step 07 checks every passage against, so it is never edited by hand.
"""
import json
import sys

from pypdf import PdfReader

from kb_common import PAGES_DIR, PDF_DIR, SOURCES


def main(keys: list[str]) -> None:
    PAGES_DIR.mkdir(parents=True, exist_ok=True)
    pdfs = sorted(PDF_DIR.glob("*.pdf"))
    if not pdfs:
        sys.exit("No PDFs in data/_work/pdf/. Run 01_download.py first.")
    for pdf in pdfs:
        key = pdf.stem
        if keys and key not in keys:
            continue
        if key not in SOURCES:
            print(f"[warn]  {key}: not in kb_common.SOURCES; add it there so citations work")
        pages = {str(i): (page.extract_text() or "") for i, page in enumerate(PdfReader(pdf).pages, start=1)}
        empty = [p for p, t in pages.items() if len(t.strip()) < 20]
        out = PAGES_DIR / f"{key}.json"
        out.write_text(json.dumps(pages, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[ok]    {key}: {len(pages)} pages → {out.name}")
        if empty:
            print(f"        pages with (almost) no text: {', '.join(empty)} — images or scans, check by hand")


if __name__ == "__main__":
    main(sys.argv[1:])

"""Step 01 — Download the source PDFs into data/_work/pdf/.

Usage:
    python scripts/01_download.py            # all sources in kb_common.SOURCES
    python scripts/01_download.py psu umass  # only these keys

Already-downloaded files are skipped. Sources marked kind="web", and any download
that fails or isn't a PDF, must be saved by hand as data/_work/pdf/<key>.pdf.
"""
import shutil
import subprocess
import sys
import urllib.request

from kb_common import PDF_DIR, SOURCES

USER_AGENT = "Mozilla/5.0 (research script)"


def fetch(url: str) -> bytes:
    """Download with Python; fall back to curl, which uses the system certificates
    (python.org installs on macOS often fail SSL checks)."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        return urllib.request.urlopen(req, timeout=60).read()
    except Exception as py_exc:
        if not shutil.which("curl"):
            raise py_exc
        res = subprocess.run(["curl", "-sSLf", "-A", USER_AGENT, "--max-time", "60", url],
                             capture_output=True)
        if res.returncode != 0:
            raise RuntimeError(res.stderr.decode(errors="replace").strip() or f"curl exit {res.returncode}")
        return res.stdout


def main(keys: list[str]) -> None:
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    manual = []
    for key, src in SOURCES.items():
        if keys and key not in keys:
            continue
        out = PDF_DIR / f"{key}.pdf"
        if out.exists():
            print(f"[skip]   {key}: already in {out.relative_to(PDF_DIR.parent.parent.parent)}")
            continue
        if src["kind"] == "web":
            manual.append((key, src["url"], "web page: open it and use Print → Save as PDF"))
            continue
        try:
            data = fetch(src["url"])
        except Exception as exc:  # network error, 403, timeout...
            manual.append((key, src["url"], f"download failed: {exc}"))
            continue
        if not data.startswith(b"%PDF"):
            manual.append((key, src["url"], "the URL did not return a PDF"))
            continue
        out.write_bytes(data)
        print(f"[ok]     {key}: {len(data) // 1024} KB")

    for key, url, why in manual:
        print(f"[MANUAL] {key}: {why}\n         {url}\n         → save as data/_work/pdf/{key}.pdf")


if __name__ == "__main__":
    main(sys.argv[1:])

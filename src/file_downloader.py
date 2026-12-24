"""Step 3: download the PDFs listed in ifad-links/ifad_pdf_links.json.

Usage:
    python src/file_downloader.py [--input FILE] [--out DIR] [--delay SECONDS]

Already-downloaded files are skipped, so you can run it again after a failure.
A report of what failed is written to <out>/download_report.json.
"""
import argparse
import json
import random
import sys
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from download_utils import candidate_urls, download_pdf, filename_for, load_json  # noqa: E402

USER_AGENT = "document-downloader/0.2 (+https://github.com/FathirAMM/document-downloader)"


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Download PDFs from the extracted link list.")
    p.add_argument("--input", default="ifad-links/ifad_pdf_links.json")
    p.add_argument("--out", default="pdf-files")
    p.add_argument("--delay", type=float, default=1.0, help="pause between downloads (seconds)")
    p.add_argument("--retries", type=int, default=3)
    return p.parse_args(argv)


def run(args, session=None, sleep=time.sleep) -> dict:
    data: dict = load_json(Path(args.input), {})
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    entries = [(pub, pdf) for pub, pdf in data.items() if pdf]
    skipped = [pub for pub, pdf in data.items() if not pdf]
    print(f"Total publications : {len(data)}")
    print(f"With PDF links     : {len(entries)}")
    print(f"No PDF (skipping)  : {len(skipped)}\n")

    session = session or requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})
    taken: set[str] = set()
    report = {"downloaded": [], "already_had": [], "failed": {}, "no_pdf_link": skipped}

    for i, (pub_url, pdf_url) in enumerate(entries, start=1):
        name = filename_for(pdf_url, taken)
        dest = out / name
        prefix = f"[{i}/{len(entries)}]"
        if dest.exists() and dest.stat().st_size > 0:
            print(f"{prefix} Already have: {name}")
            report["already_had"].append(name)
            continue
        print(f"{prefix} Downloading: {name}")
        error = download_pdf(session, candidate_urls(pdf_url), dest, retries=args.retries, sleep=sleep)
        if error:
            print(f"    ✗ {error}")
            report["failed"][pub_url] = error
        else:
            print(f"    ✔ Saved to {dest}")
            report["downloaded"].append(name)
        if i < len(entries) and args.delay > 0:
            sleep(args.delay * random.uniform(0.8, 1.2))

    (out / "download_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    ok = len(report["downloaded"]) + len(report["already_had"])
    print(f"\nDone. {ok} ready ({len(report['downloaded'])} new), {len(report['failed'])} failed.")
    if skipped:
        print(f"{len(skipped)} publications had no PDF link (listed in download_report.json).")
    return report


def main(argv=None) -> int:
    report = run(parse_args(argv))
    return 1 if report["failed"] else 0


if __name__ == "__main__":
    sys.exit(main())

import requests
import json
from pathlib import Path

INPUT_FILE = "ifad-links/ifad_pdf_links.json"
OUTPUT_DIR = Path("pdf-files")
OUTPUT_DIR.mkdir(exist_ok=True)


def clean_pdf_url(url: str) -> str:
    idx = url.lower().find(".pdf")
    return url[:idx + 4] if idx != -1 else url


def main():
    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        data: dict[str, str | None] = json.load(f)

    pdf_entries = [(pub, pdf) for pub, pdf in data.items() if pdf]
    skipped     = [pub for pub, pdf in data.items() if not pdf]

    print(f"Total publications : {len(data)}")
    print(f"With PDF links     : {len(pdf_entries)}")
    print(f"No PDF (skipping)  : {len(skipped)}\n")

    success, failed = 0, 0

    for i, (pub_url, pdf_url) in enumerate(pdf_entries, start=1):
        url      = clean_pdf_url(pdf_url)
        filename = url.split("/")[-1]
        dest     = OUTPUT_DIR / filename

        if dest.exists():
            print(f"[{i}/{len(pdf_entries)}] Already exists — skipping: {filename}")
            success += 1
            continue

        print(f"[{i}/{len(pdf_entries)}] Downloading: {filename}")
        try:
            response = requests.get(url)
            with open(dest, "wb") as f:
                f.write(response.content)
            print(f"    ✔ Saved to {dest}")
            success += 1
        except Exception as e:
            print(f"    ✗ Error: {e}")
            failed += 1

    print(f"\nDone. {success} downloaded, {failed} failed.")
    if skipped:
        print(f"\nPublications with no PDF link ({len(skipped)}):")
        for url in skipped:
            print(f"  - {url}")


if __name__ == "__main__":
    main()
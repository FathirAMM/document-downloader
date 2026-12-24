"""Helpers for downloading the PDFs found by the scrapers (no Selenium needed)."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Callable, Iterable, Optional
from urllib.parse import unquote_plus, urlparse

PDF_MAGIC = b"%PDF-"


def clean_pdf_url(url: str) -> str:
    """Cut everything after '.pdf' (IFAD links add '/<uuid>?t=...')."""
    idx = url.lower().find(".pdf")
    return url[: idx + 4] if idx != -1 else url


def safe_filename(name: str, max_len: int = 150) -> str:
    """Readable, safe file name: decode '+' and %xx, drop characters Windows rejects."""
    name = unquote_plus(name)
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .")
    name = re.sub(r"\s+", " ", name)
    if not name.lower().endswith(".pdf"):
        name += ".pdf"
    stem, ext = name[:-4], name[-4:]
    return (stem[: max_len - 4] or "document") + ext


def filename_for(pdf_url: str, taken: set[str]) -> str:
    """Name for a download that does not clash with names already used in this run."""
    base = safe_filename(urlparse(clean_pdf_url(pdf_url)).path.rsplit("/", 1)[-1] or "document.pdf")
    name, n = base, 2
    while name.lower() in taken:
        name = f"{base[:-4]} ({n}).pdf"
        n += 1
    taken.add(name.lower())
    return name


def looks_like_pdf(first_bytes: bytes) -> bool:
    """A real PDF starts with '%PDF-' (some servers add a few junk bytes first)."""
    return PDF_MAGIC in first_bytes[:1024]


def load_json(path: Path, default):
    """Read a JSON file, or return default when it's missing or empty."""
    try:
        text = Path(path).read_text(encoding="utf-8")
    except FileNotFoundError:
        return default
    return json.loads(text) if text.strip() else default


def candidate_urls(pdf_url: str) -> list[str]:
    """Try the exact link first, then the shortened '.pdf' form if it differs."""
    short = clean_pdf_url(pdf_url)
    return [pdf_url] if short == pdf_url else [pdf_url, short]


def download_pdf(
    session,
    urls: Iterable[str],
    dest: Path,
    retries: int = 3,
    timeout: float = 60,
    backoff: float = 2.0,
    sleep: Callable[[float], None] = time.sleep,
) -> Optional[str]:
    """Download the first URL that returns a real PDF to dest.

    Writes to '<dest>.part' and renames at the end, so a failed or interrupted
    download never leaves a broken file that the next run would skip.
    Returns None on success, or the last error message.
    """
    error = "no URL to try"
    tmp = dest.with_name(dest.name + ".part")
    for url in urls:
        for attempt in range(1, retries + 1):
            try:
                with session.get(url, stream=True, timeout=timeout) as resp:
                    if resp.status_code in (429, 500, 502, 503, 504):
                        raise IOError(f"HTTP {resp.status_code}")
                    if resp.status_code != 200:
                        error = f"HTTP {resp.status_code} for {url}"
                        break  # not worth retrying; try the next URL
                    chunks = resp.iter_content(chunk_size=64 * 1024)
                    first = next(chunks, b"")
                    if not looks_like_pdf(first):
                        ctype = resp.headers.get("Content-Type", "?")
                        error = f"not a PDF ({ctype}) at {url}"
                        break
                    with open(tmp, "wb") as fh:
                        fh.write(first)
                        for chunk in chunks:
                            fh.write(chunk)
                tmp.replace(dest)
                return None
            except Exception as exc:  # network errors, timeouts, 5xx
                error = f"{exc} ({url})"
                if tmp.exists():
                    tmp.unlink()
                if attempt < retries:
                    sleep(backoff ** attempt)
    return error

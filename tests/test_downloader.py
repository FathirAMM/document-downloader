"""Offline tests: a fake HTTP session stands in for the internet."""
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import download_utils as du  # noqa: E402
import file_downloader as fd  # noqa: E402

PDF = b"%PDF-1.7\n" + b"x" * 100


class FakeResponse:
    def __init__(self, status=200, body=PDF, ctype="application/pdf", fail_midway=False):
        self.status_code, self.body, self.headers = status, body, {"Content-Type": ctype}
        self.fail_midway = fail_midway

    def iter_content(self, chunk_size=1):
        yield self.body[:10]
        if self.fail_midway:
            raise IOError("connection reset")
        yield self.body[10:]

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class FakeSession:
    def __init__(self, plan):
        self.plan = {k: list(v) for k, v in plan.items()}  # url -> responses in order
        self.calls, self.headers = [], {}

    def get(self, url, stream=False, timeout=None):
        self.calls.append(url)
        queue = self.plan.get(url) or [FakeResponse(404, b"")]
        return queue.pop(0) if len(queue) > 1 else queue[0]


class UtilTests(unittest.TestCase):
    def test_clean_and_candidates(self):
        url = "https://x.org/docs/1/2/IAP_Ethiopia.pdf/03d7?t=1"
        self.assertEqual(du.clean_pdf_url(url), "https://x.org/docs/1/2/IAP_Ethiopia.pdf")
        self.assertEqual(du.candidate_urls(url), [url, "https://x.org/docs/1/2/IAP_Ethiopia.pdf"])
        self.assertEqual(du.candidate_urls("https://a/b.pdf"), ["https://a/b.pdf"])

    def test_filenames_decoded_and_unique(self):
        taken = set()
        a = du.filename_for("https://x/d/Socio-Legal+Analysis%2C+Brief.pdf/uuid?t=1", taken)
        self.assertEqual(a, "Socio-Legal Analysis, Brief.pdf")
        b1 = du.filename_for("https://x/1/ethiopia.pdf/u1", taken)
        b2 = du.filename_for("https://x/2/ethiopia.pdf/u2", taken)
        self.assertEqual((b1, b2), ("ethiopia.pdf", "ethiopia (2).pdf"))
        self.assertEqual(du.safe_filename('a:b?"c'), "a_b__c.pdf")

    def test_looks_like_pdf(self):
        self.assertTrue(du.looks_like_pdf(PDF))
        self.assertFalse(du.looks_like_pdf(b"<!DOCTYPE html><html>"))

    def test_load_json_missing_or_empty(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(du.load_json(Path(d) / "nope.json", {}), {})
            (Path(d) / "e.json").write_text("")
            self.assertEqual(du.load_json(Path(d) / "e.json", []), [])


class DownloadTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_html_error_page_is_not_saved(self):
        # Before, any response (e.g. a 'blocked' HTML page) was saved as a .pdf
        s = FakeSession({"u": [FakeResponse(200, b"<html>blocked</html>", "text/html")]})
        err = du.download_pdf(s, ["u"], self.dir / "a.pdf", sleep=lambda _: None)
        self.assertIn("not a PDF", err)
        self.assertFalse((self.dir / "a.pdf").exists())

    def test_retry_then_success_and_no_partial_file(self):
        s = FakeSession({"u": [FakeResponse(fail_midway=True), FakeResponse(503), FakeResponse()]})
        waits = []
        err = du.download_pdf(s, ["u"], self.dir / "a.pdf", sleep=waits.append)
        self.assertIsNone(err)
        self.assertEqual((self.dir / "a.pdf").read_bytes(), PDF)
        self.assertFalse((self.dir / "a.pdf.part").exists())
        self.assertEqual(len(waits), 2)

    def test_falls_back_to_short_url(self):
        s = FakeSession({"long": [FakeResponse(404, b"")], "short": [FakeResponse()]})
        self.assertIsNone(du.download_pdf(s, ["long", "short"], self.dir / "a.pdf", sleep=lambda _: None))
        self.assertEqual(s.calls, ["long", "short"])


class RunTests(unittest.TestCase):
    def test_full_run_report_and_skip_existing(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            links = {
                "pub1": "https://x/1/one.pdf/uuid?t=1",
                "pub2": "https://x/2/two.pdf",
                "pub3": None,
            }
            (d / "links.json").write_text(json.dumps(links))
            out = d / "pdfs"
            out.mkdir()
            (out / "two.pdf").write_bytes(PDF)  # already downloaded earlier
            session = FakeSession({"https://x/1/one.pdf/uuid?t=1": [FakeResponse()]})
            args = fd.parse_args(["--input", str(d / "links.json"), "--out", str(out), "--delay", "0"])
            report = fd.run(args, session=session, sleep=lambda _: None)
            self.assertEqual(report["downloaded"], ["one.pdf"])
            self.assertEqual(report["already_had"], ["two.pdf"])
            self.assertEqual(report["no_pdf_link"], ["pub3"])
            self.assertEqual(report["failed"], {})
            self.assertTrue((out / "download_report.json").exists())
            self.assertEqual(session.calls, ["https://x/1/one.pdf/uuid?t=1"])


if __name__ == "__main__":
    unittest.main()

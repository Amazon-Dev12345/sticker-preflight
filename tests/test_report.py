import unittest
from pathlib import Path

from preflight import check
from report import render


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
ORDER = EXAMPLES / "order.csv"
ART = EXAMPLES / "artwork"


class ReportTests(unittest.TestCase):
    def test_complete_html_with_matching_layout(self):
        page = render(check(ORDER, ART, EXAMPLES / "layout.csv"))
        self.assertTrue(page.startswith("<!doctype html>"))
        self.assertTrue(page.rstrip().endswith("</html>"))
        self.assertIn("Sticker preflight · PASS", page)
        self.assertIn("3 / 3", page)
        self.assertIn("60 × 35 mm", page)
        for name in ("eclipse.pdf", "ridge.pdf", "bloom.pdf"):
            self.assertIn(name, page)
        self.assertNotIn("File and layout issues", page)

    def test_missing_layout_leaves_counts_unverified(self):
        page = render(check(ORDER, ART))
        self.assertIn("Sticker preflight · UNVERIFIED", page)
        self.assertIn("Quantities unverified", page)
        self.assertIn('data-label="Placed">Unverified', page)
        self.assertNotIn("0 / 3", page)

    def test_bad_layout_shows_partial_coverage_and_row_issues(self):
        result = check(ORDER, ART, EXAMPLES / "bad-layout.csv")
        page = render(result)
        self.assertIn("Sticker preflight · FAIL", page)
        self.assertIn("1 / 3", page)
        self.assertIn('data-label="Placed">19', page)
        self.assertIn('data-label="Placed">0', page)
        self.assertIn(result["rows"][1]["issues"][0], page)

    def test_escapes_filename_and_both_issue_levels(self):
        result = check(ORDER, ART, EXAMPLES / "bad-layout.csv")
        result["rows"][1]["filename"] = "<img>&ridge.pdf"
        result["rows"][1]["issues"] = ["Missing <row>"]
        result["issues"] = ["Unknown <layout> & file"]
        page = render(result)
        self.assertIn("File and layout issues", page)
        self.assertIn("Unknown &lt;layout&gt; &amp; file", page)
        self.assertIn("&lt;img&gt;&amp;ridge.pdf", page)
        self.assertIn("Missing &lt;row&gt;", page)
        for tag in ("<img>", "<row>", "<layout>"):
            self.assertNotIn(tag, page)

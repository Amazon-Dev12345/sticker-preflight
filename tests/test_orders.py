import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook

from preflight import check, read_table


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
ART = EXAMPLES / "artwork"
ORDER = EXAMPLES / "order.csv"
LAYOUT = EXAMPLES / "layout.csv"
HEADER = "filename,width_mm,height_mm,quantity\n"


class OrderTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def table(self, content):
        path = self.root / "input.csv"
        path.write_text(content, encoding="utf-8-sig")
        return path

    def test_xlsx_matches_csv_with_reordered_columns(self):
        book = Workbook()
        book.active.append(["Quantity", "filename", "height_mm", "width_mm"])
        book.active.append([12, "eclipse.pdf", 40, 40])
        book.active.append([20, "ridge.pdf", 35, 60])
        book.active.append([8, "bloom.pdf", 50, 35])
        path = self.root / "order.xlsx"
        book.save(path)
        book.close()
        expected = check(ORDER, ART, LAYOUT)
        self.assertEqual(expected["status"], "pass")
        self.assertEqual(check(path, ART, LAYOUT), expected)
        with self.assertRaises(ValueError):
            read_table(path, layout=True)

    def test_split_placements(self):
        layout = self.table("filename,placed\nEclipse.PDF,5\n\nridge.pdf,20\n"
                            "bloom.pdf,8\neclipse.pdf,7\nridge.pdf,0\n")
        self.assertEqual(check(ORDER, ART, layout), check(ORDER, ART, LAYOUT))

    def test_short_and_missing_placements(self):
        result = check(ORDER, ART, EXAMPLES / "bad-layout.csv")
        self.assertEqual(result["status"], "fail")
        self.assertEqual([(r["placed"], r["status"]) for r in result["rows"]],
                         [(12, "pass"), (19, "fail"), (0, "fail")])

    def test_without_layout(self):
        result = check(ORDER, ART)
        self.assertFalse(result["layout_checked"])
        self.assertEqual(result["status"], "unverified")
        for row in result["rows"]:
            self.assertIsNone(row["placed"])
            self.assertEqual(row["status"], "unverified")

    def test_extras(self):
        order = self.table(HEADER + "ridge.pdf,60,35,20\n")
        result = check(order, ART, LAYOUT)
        self.assertEqual(result["status"], "fail")
        self.assertEqual(result["rows"][0]["status"], "pass")
        self.assertCountEqual(result["issues"], [
            "Extra PDF: eclipse.pdf", "Extra PDF: bloom.pdf",
            "Unexpected layout filename: eclipse.pdf",
            "Unexpected layout filename: bloom.pdf",
        ])

    def test_duplicate_order(self):
        order = self.table(HEADER + "ridge.pdf,60,35,20\nRIDGE.pdf,60,35,20")
        for row in check(order, ART)["rows"]:
            self.assertIn("Duplicate order filename", row["issues"])

    def test_sharp_s_and_double_s_are_distinct(self):
        for name in ("Straße.pdf", "Strasse.pdf"):
            (self.root / name).write_bytes((ART / "ridge.pdf").read_bytes())
        order = self.table(HEADER + "Straße.pdf,60,35,20\nStrasse.pdf,60,35,10")
        layout = self.root / "layout.csv"
        layout.write_text("filename,placed\nSTRASSE.PDF,10\nstraße.pdf,20", encoding="utf-8")
        result = check(order, self.root, layout)
        self.assertEqual(result["status"], "pass", result)
        self.assertEqual([row["placed"] for row in result["rows"]], [20, 10])

    def test_missing_and_nonregular_paths(self):
        with self.assertRaises(ValueError):
            read_table(self.root / "missing.csv")
        (self.root / "ridge.pdf").mkdir()
        result = check(ORDER, self.root)
        self.assertEqual(result["status"], "fail")
        self.assertIn("Missing PDF", result["rows"][0]["issues"])
        self.assertIn("unsafe or nonregular PDF path", result["rows"][1]["issues"][0])

    def test_invalid_filenames(self):
        for name in ("", ".pdf", "../a.pdf", r"folder\a.pdf", "/a.pdf",
                     "C:a.pdf", "a:stream.pdf", "a.png", "a\x01.pdf"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "row 2"):
                read_table(self.table(HEADER + name + ",1,1,1"))

    def test_empty_and_malformed_orders(self):
        for content in ("", HEADER + "\n,,,\n", HEADER.strip() + ",quantity\n",
                        HEADER + '"unfinished', HEADER + "a.pdf,1,2",
                        HEADER + "a.pdf,1,2,3,4"):
            with self.subTest(content=content), self.assertRaises(ValueError):
                read_table(self.table(content))

    def test_invalid_numbers(self):
        for values in ("0,1,1", "1,NaN,1", "inf,1,1", "1,1,0", "1,1,1.5", "1,,1"):
            with self.subTest(values=values), self.assertRaisesRegex(ValueError, "row 3"):
                read_table(self.table(HEADER + "\na.pdf," + values))
        for count in ("-1", "0.5", "NaN", ""):
            with self.subTest(count=count), self.assertRaisesRegex(ValueError, "row 2"):
                read_table(self.table("filename,placed\na.pdf," + count), layout=True)

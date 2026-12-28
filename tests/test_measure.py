import tempfile
import unittest
from pathlib import Path

from pypdf import PdfWriter
from pypdf.generic import FloatObject, NameObject, RectangleObject

from preflight import check, measure


class MeasurementTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.pdf = self.root / "label.pdf"

    def write_pdf(self, *, trim=True, crop=True, rotation=0, unit=1, pages=1):
        writer = PdfWriter()
        for _ in range(pages):
            page = writer.add_blank_page(width=288, height=360)
            if crop:
                page.cropbox = RectangleObject((10, 20, 154, 236))
            if trim:
                page.trimbox = RectangleObject((25, 30, 97, 174))
            page[NameObject("/Rotate")] = FloatObject(rotation)
            page[NameObject("/UserUnit")] = FloatObject(unit)
        with self.pdf.open("wb") as stream:
            writer.write(stream)

    def check_row(self, width, height, **options):
        order = self.root / "order.csv"
        order.write_text(
            f"filename,width_mm,height_mm,quantity\nlabel.pdf,{width},{height},1\n",
            encoding="utf-8",
        )
        return check(order, self.root, **options)["rows"][0]

    def assert_dimensions(self, box, width, height):
        actual_box, w, h = measure(self.pdf)
        self.assertEqual(actual_box, box)
        self.assertAlmostEqual(w, width)
        self.assertAlmostEqual(h, height)

    def test_offset_trim_overrides_crop_and_media(self):
        self.write_pdf()
        self.assert_dimensions("TrimBox", 25.4, 50.8)

    def test_fallback_measures_but_fails_preflight(self):
        for crop, box, w, h in (
            (True, "CropBox", 50.8, 76.2),
            (False, "MediaBox", 101.6, 127),
        ):
            with self.subTest(box=box):
                self.write_pdf(trim=False, crop=crop)
                self.assert_dimensions(box, w, h)
                row = self.check_row(w, h)
                self.assertEqual(row["status"], "fail")
                self.assertEqual(row["issues"], [f"Missing TrimBox, using {box}"])

    def test_rotation_and_either_order_orientation(self):
        for angle in (90, 180, 270, -90):
            with self.subTest(angle=angle):
                self.write_pdf(rotation=angle)
                expected = (25.4, 50.8) if angle == 180 else (50.8, 25.4)
                self.assert_dimensions("TrimBox", *expected)
                for w, h in (expected, expected[::-1]):
                    self.assertEqual(self.check_row(w, h)["issues"], [])

    def test_invalid_rotation(self):
        self.write_pdf(rotation=45)
        with self.assertRaisesRegex(ValueError, "rotation"):
            measure(self.pdf)

    def test_multiple_pages(self):
        self.write_pdf(pages=2)
        with self.assertRaisesRegex(ValueError, "one page, found 2"):
            measure(self.pdf)
        self.assertEqual(self.check_row(25.4, 50.8)["status"], "fail")

    def test_user_unit(self):
        self.write_pdf(unit=1.5)
        self.assert_dimensions("TrimBox", 38.1, 76.2)
        for unit in (0, -1):
            with self.subTest(unit=unit):
                self.write_pdf(unit=unit)
                with self.assertRaises(ValueError):
                    measure(self.pdf)

    def test_tolerance_is_inclusive_on_both_axes(self):
        self.write_pdf()
        self.assertEqual(self.check_row(25.5, 50.8, tolerance=0.1)["issues"], [])
        self.assertEqual(self.check_row(25.65, 50.55)["issues"], [])
        for w, h in ((25.651, 50.8), (25.4, 50.549)):
            with self.subTest(width=w, height=h):
                row = self.check_row(w, h)
                self.assertIn("Size mismatch", row["issues"][0])
                self.assertEqual(self.check_row(w, h, tolerance=0.3)["issues"], [])
        self.assertEqual(self.check_row(25.4, 50.8, tolerance=0)["issues"], [])

    def test_invalid_tolerance(self):
        self.write_pdf()
        for value in (-1, "NaN", "inf"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.check_row(25.4, 50.8, tolerance=value)

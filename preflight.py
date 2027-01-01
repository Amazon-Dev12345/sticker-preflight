"""Check ordered sticker sizes and quantities against PDFs and a placement list."""

import argparse
from collections import Counter
import csv
from decimal import Decimal, InvalidOperation
import json
import math
from pathlib import Path, PureWindowsPath
import sys


def number(value, *, count=False, zero=False):
    text = str(value).strip()
    # Decimal silently strips underscores, even in malformed cells like 2__0.
    if "_" in text:
        raise ValueError(f"invalid number {value!r}")
    try:
        n = Decimal(text)
    except InvalidOperation:
        raise ValueError(f"invalid number {value!r}") from None
    if not n.is_finite() or n < 0 or (not zero and n == 0):
        raise ValueError(f"expected a {'nonnegative' if zero else 'positive'} number")
    if count:
        if n != n.to_integral_value() or n > sys.maxsize:
            raise ValueError("expected an integer count in range")
        return int(n)
    if not math.isfinite(float(n)) or (n and not float(n)):
        raise ValueError("number out of range")
    return float(n)


def parse_rows(rows, layout, *, decimal_comma=False):
    fields = ("filename", "placed") if layout else (
        "filename", "width_mm", "height_mm", "quantity"
    )
    header = [str(x or "").strip().lower() for x in next(rows, ())]
    for field in fields:
        if header.count(field) != 1:
            raise ValueError(f"expected exactly one {field} column")
    indexes = [header.index(f) for f in fields]
    result = []
    for line, cells in enumerate(rows, 2):
        if all(x is None or not str(x).strip() for x in cells):
            continue
        if len(cells) != len(header):
            raise ValueError(f"row {line}: wrong column count")
        name, *values = [cells[i] for i in indexes]
        name = str(name or "").strip()
        if (PureWindowsPath(name).name != name or ":" in name or
                not name.lower().endswith(".pdf") or len(name) <= 4 or
                any(ord(c) < 32 for c in name)):
            raise ValueError(f"row {line}: expected a plain PDF filename")
        try:
            item = {"filename": name}
            if layout:
                item["placed"] = number(values[0], count=True, zero=True)
            else:
                width, height, quantity = values
                if decimal_comma:
                    width, height = width.replace(",", "."), height.replace(",", ".")
                item.update(width_mm=number(width), height_mm=number(height),
                            quantity=number(quantity, count=True))
            result.append(item)
        except ValueError as exc:
            raise ValueError(f"row {line}: {exc}") from exc
    if not layout and not result:
        raise ValueError("empty order")
    return result


def read_table(path, layout=False):
    try:
        if not layout and path.suffix.lower() == ".xlsx":
            from openpyxl import load_workbook
            book = load_workbook(path, read_only=True, data_only=True)
            try:
                return parse_rows(book.active.values, layout)
            finally:
                book.close()
        if path.suffix.lower() != ".csv":
            raise ValueError("expected CSV" if layout else "expected CSV or XLSX")
        with path.open(encoding="utf-8-sig", newline="") as stream:
            # Localized Excel exports often use semicolons and decimal commas.
            # Inspect only the header, so dimensions never influence detection.
            try:
                separator = csv.Sniffer().sniff(stream.readline(), delimiters=",;").delimiter
            except csv.Error:
                separator = ","
            stream.seek(0)
            return parse_rows(csv.reader(stream, delimiter=separator, strict=True), layout,
                              decimal_comma=separator == ";")
    except Exception as exc:
        raise ValueError(f"{path}: {exc}") from exc


def measure(path):
    from pypdf import PdfReader

    with path.open("rb") as stream:
        pdf = PdfReader(stream)
        if len(pdf.pages) != 1:
            raise ValueError(f"expected one page, found {len(pdf.pages)}")
        page = pdf.pages[0]
        for box in ("TrimBox", "CropBox", "MediaBox"):
            if "/" + box in page:
                break
        left, bottom, right, top = map(float, page["/" + box])
        scale = number(page.user_unit) * 25.4 / 72
        width = number((right - left) * scale)
        height = number((top - bottom) * scale)
        rotation = float(page.get("/Rotate", 0))
        if rotation % 90:
            raise ValueError("invalid page rotation")
        if rotation % 180:
            width, height = height, width
        return box, width, height


def check(order, artwork, layout=None, tolerance=0.25):
    orders = read_table(Path(order))
    root = Path(artwork).resolve(strict=True)
    tolerance = number(tolerance, zero=True)
    issues = []
    files = {}
    for path in sorted(root.iterdir()):
        if path.suffix.lower() == ".pdf":
            files.setdefault(path.name.lower(), []).append(path)
    names = {row["filename"].lower() for row in orders}
    for key in sorted(files.keys() - names):
        issues.extend(f"Extra PDF: {p.name}" for p in files[key])
    placements = {}
    if layout is not None:
        for entry in read_table(Path(layout), layout=True):
            key = entry["filename"].lower()
            if key not in names and key not in placements:
                issues.append(f"Unexpected layout filename: {entry['filename']}")
            placements[key] = placements.get(key, 0) + entry["placed"]

    counts = Counter(row["filename"].lower() for row in orders)
    success = "pass" if layout is not None else "unverified"
    for row in orders:
        key = row["filename"].lower()
        errors = []
        placed = placements.get(key, 0) if layout is not None else None
        row.update(issues=errors, placed=placed, actual_width_mm=None,
                   actual_height_mm=None, box=None)
        if counts[key] > 1:
            errors.append("Duplicate order filename")
        if placed is not None and placed != row["quantity"]:
            errors.append(f"Quantity mismatch: ordered {row['quantity']}, placed {placed}")
        paths = files.get(key, [])
        if not paths:
            errors.append("Missing PDF")
        elif len(paths) > 1:
            errors.append("Duplicate PDF filenames")
        else:
            path = paths[0]
            try:
                if path.is_symlink() or path.resolve(strict=True).parent != root or not path.is_file():
                    raise ValueError("unsafe or nonregular PDF path")
                box, w, h = measure(path)
                row.update(box=box, actual_width_mm=round(w, 6), actual_height_mm=round(h, 6))
                if box != "TrimBox":
                    errors.append(f"Missing TrimBox, using {box}")
                # Allow for binary round-off when the measured delta is exactly the limit.
                if not any(abs(x - row["width_mm"]) <= tolerance + 1e-9 and
                           abs(y - row["height_mm"]) <= tolerance + 1e-9
                           for x, y in ((w, h), (h, w))):
                    errors.append(f"Size mismatch: measured {w:.3f} x {h:.3f} mm")
            except ImportError:
                raise
            except Exception as exc:
                errors.append(f"Invalid PDF: {exc}")
        row["status"] = "fail" if errors else success
    failed = issues or any(row["issues"] for row in orders)
    return dict(status="fail" if failed else success, tolerance_mm=tolerance,
                layout_checked=layout is not None, issues=issues, rows=orders)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("order", type=Path)
    parser.add_argument("artwork", type=Path)
    parser.add_argument("--layout", type=Path)
    parser.add_argument("--tolerance", default=0.25, help="size tolerance in mm (default 0.25)")
    parser.add_argument("--html", type=Path)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args(argv)
    try:
        data = check(args.order, args.artwork, args.layout, args.tolerance)
        protected = [args.order] + ([args.layout] if args.layout else [])
        for output in (args.html, args.json):
            if output:
                if output.is_symlink() or (output.exists() and output.stat().st_nlink > 1):
                    raise ValueError(f"linked report destination: {output}")
                if output.resolve().suffix.lower() == ".pdf" or any(
                    output.resolve() == p.resolve() or
                    (output.exists() and output.samefile(p)) for p in protected
                ):
                    raise ValueError(f"unsafe report destination: {output}")
                protected.append(output)
        if args.html:
            from report import render
            args.html.write_text(render(data), encoding="utf-8")
        if args.json:
            args.json.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError, ImportError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    print(f"{data['status'].upper()} | {len(data['rows'])} order rows")
    if not data["layout_checked"]:
        print("Quantities unverified (no layout supplied)")
    for issue in data["issues"]:
        print(issue)
    for row in data["rows"]:
        print(row["status"].upper(), row["filename"], " | ".join(row["issues"]))
    return int(data["status"] != "pass")


if __name__ == "__main__":
    sys.exit(main())

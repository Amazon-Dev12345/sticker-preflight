# Sticker Preflight

Check sticker PDF sizes and placement counts against a print order. Run locally and share the HTML report, or export JSON for automation.

![Example preflight](docs/preview.png)

Order and layout CSV files may use commas or semicolons as separators. For semicolon-delimited files, dimensions can use a decimal comma. Quantities must remain whole numbers.

## Windows app

[Download the Windows x64 ZIP](https://github.com/Amazon-Dev12345/sticker-preflight/releases/latest/download/sticker-preflight-windows-x64.zip), extract the whole folder and open `sticker-preflight.exe`. No Python installation is needed. Select **Load example** or browse to your own files. Choose a destination and select **Create report** to open a new local report in your browser. The app creates a fresh folder each time.

The Windows builds are unsigned. To build from a clean Git checkout on x64 Windows, install the project's Python dependencies and PyInstaller 6. Run `python build_windows.py` to produce the portable folder and ZIP in `dist/`.

## 30-second quickstart

From the repository root with Python 3.11+ installed, run

```sh
python -m pip install -r requirements.txt
python preflight.py examples/order.csv examples/artwork --layout examples/layout.csv --html report.html
```

Expect `PASS` for all three designs. Open `report.html` in a browser to compare ordered and measured sizes. Add `--json report.json` for machine-readable results.

Try the incomplete layout to see a failure.

```sh
python preflight.py examples/order.csv examples/artwork --layout examples/bad-layout.csv
```

The layout lists 19 of 20 copies of `ridge.pdf` and omits all 8 copies of `bloom.pdf`. The command reports both shortages and exits with code 1.

## Check your own order

- **Order** — Use a UTF-8 CSV or the active worksheet of an XLSX workbook. Include `filename,width_mm,height_mm,quantity`. Give each PDF one row, positive dimensions in millimetres and a positive whole-number quantity.
- **Artwork** — Put single-page PDFs directly in one folder. Use plain filenames without paths. Matching ignores case. Missing, extra, duplicate or unreadable PDFs fail the check.
- **Layout** — Supply a UTF-8 CSV with `filename,placed`. Counts must be nonnegative integers. Repeated rows add up across sheets. Omitted designs count as zero and unexpected filenames fail the check.

### What the result means

The size check uses the PDF TrimBox and accepts either orientation. Each dimension may differ by up to 0.25 mm. Use `--tolerance 0.1` for a tighter limit. A missing TrimBox fails the check even when the fallback CropBox or MediaBox matches.

The quantity check trusts the placement CSV. It cannot verify the actual printed sheet, overlaps, bleed or cut paths. Omit `--layout` to check artwork alone. Clean artwork then receives `UNVERIFIED` because quantities remain unchecked.

| Exit code | Meaning |
| --- | --- |
| 0 | All checks passed, including quantities |
| 1 | A check failed, a PDF was unreadable or quantities are unverified |
| 2 | Invalid arguments, unreadable order or layout table, inaccessible artwork folder or report write error |

## Tests

```sh
python -m unittest discover -s tests
```

Released under the [MIT License](LICENSE).

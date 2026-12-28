"""Standalone, offline HTML report for preflight.check results."""

from html import escape
from string import Template


def _text(value):
    return escape(str(value))


def _issues(messages):
    if not messages:
        return ""
    return "<ul>" + "".join(f"<li>{_text(m)}</li>" for m in messages) + "</ul>"


def _size(w, h):
    if w is None or h is None:
        return "Unavailable"
    def mm(value):
        rounded = f"{value:.3f}".rstrip("0").rstrip(".")
        return rounded if rounded != "0" else "&lt;0.001"
    return f"{mm(w)} × {mm(h)} mm"


def _line(row):
    status = row["status"]
    placed = "Unverified" if row["placed"] is None else _text(row["placed"])
    return f"""
    <tr role="row" data-status="{_text(status)}">
      <th role="rowheader" scope="row"><bdi>{_text(row['filename'])}</bdi>{_issues(row['issues'])}</th>
      <td role="cell" data-label="Ordered size">{_size(row['width_mm'], row['height_mm'])}</td>
      <td role="cell" data-label="PDF size">{_size(row['actual_width_mm'], row['actual_height_mm'])}
        <small>{_text(row['box'] or 'No measurement')}</small></td>
      <td role="cell" data-label="Ordered">{_text(row['quantity'])}</td>
      <td role="cell" data-label="Placed">{placed}</td>
      <td role="cell" data-label="Result"><strong class="{_text(status)}">{_text(status.upper())}</strong></td>
    </tr>"""


def render(data):
    """Render the complete report, including all rows when printed."""
    rows = data["rows"]
    checked = data["layout_checked"]
    status = data["status"]
    summary = {
        "pass": "PDF sizes and layout counts match the order.",
        "fail": "Hold for review. Resolve the listed issues before printing.",
        "unverified": "PDF sizes match. Supply a layout to check quantities.",
    }[status]
    matches = sum(r["placed"] == r["quantity"] for r in rows)
    coverage = f"{matches} / {len(rows)}" if checked else "Unverified"
    note = ("Placement counts come from the layout list. Physical positions are outside this check."
            if checked else "Quantities unverified (no layout supplied).")
    alerts = _issues(data["issues"])
    if alerts:
        alerts = f'<aside><h2>File and layout issues</h2>{alerts}</aside>'
    return _PAGE.substitute(
        style=_text(status), status=_text(status.upper()), summary=summary,
        count=len(rows), ordered=sum(r["quantity"] for r in rows),
        failed=sum(r["status"] == "fail" for r in rows), coverage=coverage,
        note=note, alerts=alerts, tolerance=_text(data["tolerance_mm"]),
        lines="".join(map(_line, rows)),
    )


_PAGE = Template("""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Sticker preflight · $status</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#f2f4fa;color:#102254;font:16px/1.45 Arial,sans-serif;font-variant-numeric:tabular-nums}
main{width:min(1160px,94%);margin:4vw auto}
header{background:#102760;color:white;padding:clamp(20px,4vw,48px);border-top:8px solid #ffdc36}
.brand,dt,thead,strong{font:bold 12px/1.4 monospace;text-transform:uppercase;letter-spacing:.07em}
.brand{color:#ffdc36;display:flex;align-items:center;gap:12px}
.brand:before{content:"";width:32px;height:32px;background:linear-gradient(135deg,#ffdc36 68%,white 69%);border-radius:50% 50% 8% 50%}
h1{font-size:clamp(34px,6vw,78px);letter-spacing:-.055em;line-height:1;margin:24px 0}
p,dl,dd,h2{margin:0}
header p,.tools{display:flex;align-items:center;gap:14px;flex-wrap:wrap}
strong{padding:5px 9px;border-radius:4px;display:inline-block}
.fail{background:#ffe5e1;color:#992918}
.pass{background:#d6f7e9;color:#095744}
.unverified{background:#ffdc36;color:#102254}
dl{display:grid;grid-template-columns:repeat(4,1fr);background:#ffdc36}
dl div{padding:20px;border:1px solid #1022541c}
dd{font-size:clamp(20px,2.4vw,32px);font-weight:bold;letter-spacing:-.04em;overflow-wrap:anywhere}
aside{background:white;border-left:5px solid #b33923;padding:16px;margin-top:24px}
h2{font-size:22px;letter-spacing:-.03em}
ul{color:#992918;font-size:14px;font-weight:normal;margin:6px 0 0;padding-left:18px;overflow-wrap:anywhere}
section{margin-top:32px}
.tools{margin:14px 0;font-size:14px}
input,button{accent-color:#102760;font:inherit}
input[type=search],button{padding:10px 14px;border:1px solid #8794b1;border-radius:5px;max-width:100%}
button{background:#102760;color:white;cursor:pointer;margin-left:auto}
table{width:100%;border-collapse:collapse;background:white;font-size:15px}
thead{background:#102760;color:white}
td,th{padding:16px 12px;text-align:left;vertical-align:top;border-bottom:1px solid #d6dcec;overflow-wrap:anywhere}
tbody th{width:30%}
small,footer,output{color:#485878}
small{display:block}
footer,#empty{padding:16px 0;font-size:14px}
[hidden]{display:none!important}
@media screen and (max-width:850px){
dl{grid-template-columns:1fr 1fr}
dl div{padding:12px}
table,tbody,tr,tbody th{display:block;width:100%}
thead{position:absolute;clip-path:inset(100%);height:1px;overflow:hidden}
tbody th{background:#e2e8f7}
td{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;padding:9px 12px}
td:before{content:attr(data-label);font-weight:bold;margin-right:auto}
}
@media print{
@page{margin:12mm}
body,table,ul,footer{font-size:9pt}
main{width:100%;margin:0}
header{padding:0 0 12px;border:0}
h1{font-size:26pt;margin:8px 0}
*,strong{color:black!important;background:white!important}
strong{border:1px solid}
.tools,#empty,.brand{display:none!important}
tbody tr[hidden]{display:table-row!important}
td,th,dl div{padding:6px}
thead,dt,strong{font-size:8pt}
dd{font-size:13pt}
tr,aside{break-inside:avoid}
h2{break-after:avoid}
}
</style>
</head>
<body><main>
<header>
<div class="brand">Production control / PDF</div>
<h1>Sticker preflight</h1>
<p><strong class="$style">$status</strong> $summary</p>
</header>
<dl>
<div><dt>Order rows</dt><dd>$count</dd></div>
<div><dt>Stickers ordered</dt><dd>$ordered</dd></div>
<div><dt>Rows matching quantity</dt><dd>$coverage</dd></div>
<div><dt>Failed rows</dt><dd>$failed</dd></div>
</dl>
$alerts
<section>
<h2 id="heading">Artwork checks</h2>
<div class="tools" hidden>
<input id="search" type="search" placeholder="Search files or issues" aria-label="Search files or issues">
<label><input id="issues" type="checkbox"> Issues only</label>
<output aria-live="polite"></output>
<button type="button">Print full report</button>
</div>
<table role="table" aria-labelledby="heading">
<thead role="rowgroup"><tr role="row"><th scope="col">Artwork</th><th scope="col">Ordered size</th><th scope="col">PDF size / box</th>
<th scope="col">Ordered</th><th scope="col">Placed</th><th scope="col">Result</th></tr></thead>
<tbody role="rowgroup">$lines</tbody>
</table>
<p id="empty" hidden>No matching rows.</p>
</section>
<footer>Size tolerance ±$tolerance mm per side. Rotated sizes accepted. $note</footer>
</main>
<script>
const rows = document.querySelectorAll('tbody tr');
const query = document.querySelector('#search');
const issues = document.querySelector('#issues');
function filterRows() {
  const term = query.value.trim().toLowerCase();
  let shown = 0;
  for (const row of rows) {
    row.hidden = (issues.checked && row.dataset.status !== 'fail') ||
      !row.cells[0].textContent.toLowerCase().includes(term);
    if (!row.hidden) shown++;
  }
  document.querySelector('output').textContent = shown + ' of ' + rows.length + ' rows';
  document.querySelector('#empty').hidden = shown !== 0;
}
query.addEventListener('input', filterRows);
issues.addEventListener('change', filterRows);
document.querySelector('button').addEventListener('click', () => window.print());
filterRows();
document.querySelector('.tools').hidden = false;
</script>
</body></html>
""")

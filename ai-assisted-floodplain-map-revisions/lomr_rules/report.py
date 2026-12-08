"""Produce a portable review record and matching machine-readable outputs."""

import csv
import io
import json
import os
import tempfile
from html import escape
from pathlib import Path
from urllib.parse import quote, urlsplit


def _label(value):
    words = value.replace("_", " ")
    if value.startswith(("clomr_", "lomr_")):
        acronym, rest = words.split(" ", 1)
        return f"{acronym.upper()} {rest}"
    return words.capitalize()


def _status(row):
    return row["evidence_status"] if row["applicability"] == "applies" else row["applicability"]


def _ref_target(reference, package_root, out):
    ref = os.path.relpath(package_root / reference["path"], out).replace(os.sep, "/")
    encoded = quote(ref, safe="/.")
    page = reference.get("page")
    return f"{encoded}#page={page}" if page else encoded


def _linked_evidence(references, root, out, html=True):
    seen = set()
    links = []
    for ref in references:
        if ref["id"] in seen:
            continue
        seen.add(ref["id"])
        href = _ref_target(ref, root, out)
        title = f"{ref['id']} {ref['locator']}"
        if html:
            links.append(f'<a href="{escape(href)}">{escape(title)}</a>')
        else:
            links.append(f"[{title}]({href})")
    return ("<br>" if html else ", ").join(links)


def _source_links(sources):
    links = []
    for source in sources:
        title = escape(f"{source['title']}, {source['locator']}")
        target = urlsplit(source["url"])
        if target.scheme != "https" or not target.netloc:
            links.append(title)
        else:
            links.append(f'<a href="{escape(source["url"])}">{title}</a>')
    return "<br>".join(links)


def _profile_rows(profiles):
    return "".join(
        "<tr>" + "".join(f"<td>{escape(str(cell))}</td>" for cell in (
            row["section"], row["location"], row.get("project_minus_pre", "Withheld"),
            row.get("project_minus_fis", "Withheld"), row.get("datum", ""),
            row.get("reason", "Compared"),
        )) + "</tr>"
        for row in profiles
    )


def render_html(result, root, out):
    case = result["case"]
    counts = {key: sum(_status(row) == key for row in result["checklist"]) for key in (
        "missing", "conflicting", "unresolved", "unchecked",
    )}
    rows = []
    for row in result["checklist"]:
        status = _status(row)
        links = _linked_evidence(row["trigger_evidence"] + row["evidence"], root, out)
        title = escape(row["title"])
        notes = escape(" ".join(part for part in (row["note"], row["next_action"]) if part))
        rows.append(
            f'<tr><th scope="row">{escape(row["id"])}<br>{title}</th>'
            f'<td><span class="status {escape(status)}">{escape(_label(status))}</span></td>'
            f"<td>{notes}</td><td>{links}</td><td>{_source_links(row['sources'])}</td></tr>"
        )
    profile_rows = _profile_rows(result["qa"]["profiles"])
    application = result["application"]
    date_note = ""
    if application.get("effective_date"):
        date_note = f" | Simulated effective date {escape(application['effective_date'])}"
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>LOMR Pro AI · Synthetic MT-2 review</title>
<style>
:root{{--ink:#142b3c;--muted:#537083;--line:#d8e2e9;--panel:#eef4f9;--accent:#144e77}}
*{{box-sizing:border-box}}
body{{margin:0;background:#f8fafc;color:var(--ink);font:15px/1.55 system-ui,sans-serif}}
main{{max-width:1200px;margin:auto;padding:2.6rem 2.1rem 3.5rem}}
header{{border-top:4px solid var(--accent);padding-top:1.4rem}}
h1{{font-size:2.1rem;line-height:1.15;margin:.3rem 0}} h2{{font-size:1.25rem;margin:1.65rem 0 .6rem}}
.kicker{{color:var(--accent);font-weight:700;letter-spacing:.06em;font-size:.85rem;text-transform:uppercase}}
.summary{{background:var(--panel);padding:.85rem 1rem;margin-top:1rem;border-radius:.35rem}}
.meta{{color:var(--muted)}} a{{color:var(--accent);text-underline-offset:.14em}}
.scroll{{overflow:auto}} table{{width:100%;border-collapse:collapse;background:#fff}}
th,td{{border-bottom:1px solid var(--line);text-align:left;padding:.72rem;vertical-align:top}}
thead th{{background:var(--panel)}} tbody th{{min-width:9rem}}
.status{{display:inline-block;border-radius:.25rem;padding:.1rem .35rem;background:#e8f1f8;font-weight:650}}
.missing,.conflicting{{background:#fde9e4;color:#803824}}
.unresolved,.unchecked{{background:#fff3d5;color:#715310}}
@media print{{main{{padding:0}} .scroll{{overflow:visible}} body{{background:#fff}} tr{{break-inside:avoid}}}}
</style>
</head>
<body><main>
<header>
<div class="kicker">LOMR Pro AI v0.1 · Rules-only pilot</div>
<h1>Synthetic MT-2 review</h1>
<p class="meta">{escape(case["case_id"])} / {escape(case["submission_id"])} ·
{escape(case["flooding_source"])} · {escape(case["reach"])}</p>
</header>
<p>{escape(_label(application["status"]))} as of {escape(application["as_of"])}{date_note}.
The rule results describe evidence on file for this research exercise.</p>
<p class="summary"><strong>{len(result["findings"])} items for review</strong> ·
{counts["missing"]} missing · {counts["conflicting"]} conflicting ·
{counts["unresolved"]} unresolved · {counts["unchecked"]} unchecked</p>
<h2>Model profile comparisons</h2>
<div class="scroll"><table>
<thead><tr><th scope="col">Section</th><th scope="col">Location</th>
<th scope="col">Project − pre-project (ft)</th><th scope="col">Project − effective FIS (ft)</th>
<th scope="col">Datum</th><th scope="col">Evidence check</th></tr></thead>
<tbody>{profile_rows or '<tr><td colspan="6">No comparable profiles for this run.</td></tr>'}</tbody>
</table></div>
<h2>Checklist and source evidence</h2>
<div class="scroll"><table>
<thead><tr><th scope="col">Check</th><th scope="col">Status</th><th scope="col">Finding</th>
<th scope="col">Case evidence</th><th scope="col">Authority or method</th></tr></thead>
<tbody>{"".join(rows)}</tbody></table></div>
<p class="meta">Rules {escape(result["ruleset"]["id"])} · Submission snapshot {escape(result["snapshot_id"][:12])}</p>
</main></body></html>
'''


def render_findings(result, root, out):
    case = result["case"]
    lines = [
        "# Generated findings",
        "",
        f"Synthetic case {case['case_id']}, submission {case['submission_id']}.",
        "",
        f"Application status on {result['application']['as_of']} is **{_label(result['application']['status'])}**.",
        "",
    ]
    for row in result["findings"]:
        references = _linked_evidence(row["trigger_evidence"] + row["evidence"], root, out, html=False)
        lines.extend([
            f"## {row['id']} {row['title']}", "",
            f"**{_label(_status(row))}.** {row['note']} {row['next_action']}", "",
        ])
        if references:
            lines.extend([f"Case evidence {references}.", ""])
        sources = ", ".join(f"[{source['title']}]({source['url']})" for source in row["sources"])
        lines.extend([f"Authority or method {sources}.", ""])
    lines.extend(["## Hydraulic observations", "",
                  "| Cross section | Location | Project minus pre-project (ft) | Project minus effective FIS (ft) |",
                  "| --- | --- | --- | --- |"])
    for section in result["qa"]["profiles"]:
        lines.append(
            f"| {section['section']} | {section['location']} | {section.get('project_minus_pre', 'Withheld')} "
            f"| {section.get('project_minus_fis', 'Withheld')} |"
        )
    lines.extend(["", "Exercise profile comparisons use the matching base flood, feet, and the datum recorded in the input.", ""])
    return "\n".join(lines)


def render_csv(result, root, out):
    fields = ("id", "title", "authority_type", "applicability", "evidence_status",
              "expected_roles", "missing_roles", "authority", "evidence", "note", "next_action")
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    for row in result["checklist"]:
        clean = {key: row[key] for key in fields if key not in {"authority", "evidence"}}
        for key in ("expected_roles", "missing_roles"):
            clean[key] = ", ".join(row[key])
        clean["authority"] = "\n".join(f"{ref['title']} {ref['locator']} {ref['url']}" for ref in row["sources"])
        clean["evidence"] = "\n".join(
            f"{ref['id']} {_ref_target(ref, root, out)} {ref['locator']}"
            for ref in row["trigger_evidence"] + row["evidence"]
        )
        writer.writerow(clean)
    return buffer.getvalue()


def write_reports(out, result, package_root):
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    rendered = {
        "review.json": json.dumps(result, indent=2, ensure_ascii=False) + "\n",
        "checklist.csv": render_csv(result, package_root, out),
        "findings.md": render_findings(result, package_root, out),
        "review.html": render_html(result, package_root, out),
    }
    for name, data in rendered.items():
        temp = tempfile.NamedTemporaryFile(dir=out, delete=False, suffix=".tmp")
        temporary = Path(temp.name)
        try:
            with temp:
                temp.write(data.encode())
            temporary.replace(out / name)
        finally:
            temporary.unlink(missing_ok=True)
    return tuple(out / name for name in rendered)

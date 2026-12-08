"""Create the fictional Section 8 packet and its controlled variants."""

import csv
import hashlib
import json
import os
import subprocess
import tempfile
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph


PROJECT = Path(__file__).resolve().parents[1]
CASE = PROJECT / "fixtures" / "bridge-channel"
ASSETS = CASE / "evidence"
CASE_ID = "SYN-BC-001"
STATIONS = {
    "XS-U": ("upstream limit", "103.00", "103.03", "103.06"),
    "XS-B": ("bridge", "101.40", "101.42", "101.60"),
    "XS-D": ("downstream limit", "100.20", "100.25", "100.29"),
}

PACKET = [
    ("Project and flooding source", [
        ("Project", "Replace the previously modeled bridge at XS-B and modify the channel on the Demonstration Reach of Example River, in fictional Example Borough."),
        ("Effective setting", "The exercise uses an effective Zone AE floodplain and an adopted regulatory floodway. The existing bridge is represented in the effective model. The proposed geometry encroaches into the adopted floodway."),
        ("Requested action", "The project is proposed. The applicant requests a CLOMR supporting changes to base flood elevations and the floodway. The modeled base-flood water surface increases near the bridge."),
        ("Hydrology", "The base-flood flow for the compared sections is 2,500 cubic feet per second. The exercise changes hydraulic geometry while retaining its effective flood discharge."),
        ("Jurisdiction assumptions", "The modeled effects are inside Example Borough. Example Borough has the assumed floodway jurisdiction for this exercise."),
        ("Inventory", "The benchmark manifest includes this packet, normalized profiles, map data and model references. Separately indexed exercise supplements provide the corrected and follow-up cases."),
    ]),
    ("Form 1 exercise record", [
        ("Application", "CLOMR. Replacement bridge and channelization on Example River, Demonstration Reach."),
        ("Community and panel", "Example Borough, fictional effective panel SYN0001A, dated October 1, 2020."),
        ("Requested changes", "Base flood elevations and regulatory floodway."),
        ("Assessment", "Application, fees and notices in this packet are fictional exercise records. Certification and concurrence fields are represented as evidence categories."),
    ]),
    ("Form 2 exercise record", [
        ("Analysis", "One-dimensional steady-flow profile. The revised water-surface elevations reflect bridge and channel geometry changes at the same exercise discharge."),
        ("Source", "Profiles are provided in profiles.csv. Each row gives the exercise cross section, event, flow, run, water-surface elevation, units and vertical datum."),
        ("Boundary tie-ins", "Compare the upstream and downstream revision limits to the effective FIS and pre-project records independently."),
        ("Model inventory", "The exercise supplies the plan register and normalized results. The applicable native hydraulic model input and output files are absent from the benchmark."),
    ]),
    ("Form 3 Section C exercise record", [
        ("Structure", "Replacement for the bridge at XS-B, a crossing previously modeled in the effective study."),
        ("Design evidence", "The plan record on page 5 identifies the bridge opening, channel grading and three comparison cross sections."),
        ("Sediment response", "Yes. Sediment can affect the hydraulic response at the affected channel and crossing. The case reviewer recorded the affirmative response for the applicable Section F trigger."),
    ]),
    ("Design and effective baseline records", [
        ("Design", "Exercise plans show a revised bridge opening and channel grading near XS-B. The pre-project section locations are cross-walked to the proposed profile table."),
        ("Effective map", "Fictional FIRM panel SYN0001A dated October 1, 2020, with an effective Zone AE floodway. The effective FIS profile values are tabulated in profiles.csv."),
        ("Spatial evidence", "bridge_channel.gpkg contains the exercise revision limits, bridge point, cross sections, effective floodway and revised floodway. Coordinates are schematic and use EPSG:26915."),
        ("Vertical reference", "The comparison values use feet and the NAVD88 label. All values and geometries were made for this exercise."),
    ]),
    ("Hydraulic report exercise record", [
        ("Plans", "Effective reconstruction D-01, pre-project P-01 and proposed P-02 characterize the comparison stages. The normalized profile table uses an effective FIS row for the map baseline."),
        ("Comparison locations", "XS-U is the upstream limit, XS-B is near the structure and XS-D is the downstream limit."),
        ("Map provenance declaration", "The hydraulic report names FW-03 as the producing run for the revised_floodway layer in bridge_channel.gpkg. The associated terrain is TERRAIN-SYN-01."),
        ("Evidence status", "This training report records precomputed exercise values. A technical review would require the native model files and evaluation of the associated plans and outputs."),
    ]),
    ("Conditional application support records", [
        ("Fee or exemption", "The exercise file includes a mock exemption entry supporting the conditional application."),
        ("Alternatives", "The exercise alternatives record compares a different bridge opening, relocated grading and the selected geometry. Feasibility findings are fictional."),
        ("Individual notice", "The exercise register records simulated individual notices within the modeled impact area for the proposed encroachment."),
        ("Community floodway notice", "A distinct exercise record represents the community's notice of intent to revise the floodway."),
        ("Structure certification record", "A mock certification record represents the case statement about structures within the increased-elevation impact area. It is unsigned."),
    ]),
]

SUPPLEMENT = [
    ("Form 3 Section B exercise record", [
        ("Channel work", "Modify the channel alongside the bridge opening, using the exercise plans and proposed geometry."),
        ("Sediment response", "Yes. Use the associated Section F exercise record."),
    ]),
    ("Form 3 Section F exercise record", [
        ("Sediment analysis", "Synthetic support record for the affirmative sediment response. It identifies the affected bridge and channel reach and documents the exercise assumption that sediment effects warrant evaluation."),
        ("Use in the control", "This record tests inventory and rule applicability. It provides a placeholder for reviewed sediment calculations in an actual submittal."),
    ]),
]

LATER = [
    ("Mock CLOMR", [
        ("Simulated issuance", "July 1, 2026. Case SYN-BC-001. Conditional approval in the exercise follows the design footprint identified in the initial package."),
        ("Status", "This simulated conditional action is tied to the design package."),
    ]),
    ("Mock ordinance record", [
        ("Adoption and transmittal", "The exercise ordinance was adopted July 20, 2026, and the evidence transmitted July 22, 2026. The exercise permit date is July 29, 2026."),
        ("Coverage", "The toy record incorporates the revised elevation and floodway evidence for the completed phase of the same project."),
    ]),
    ("Mock as-built and hydraulic record", [
        ("Completed project", "The exercise bridge and channel work is complete. This page represents the associated as-built record and simulated certification."),
        ("Forms", "The companion Form 1 exercise record for this phase requests a LOMR. The Form 2 exercise record uses the post-project profile table and the same base-flood flow."),
        ("Map provenance declaration", "The as-built hydraulic report names FW-04 for revised_floodway in bridge_channel.gpkg on terrain TERRAIN-SYN-01."),
    ]),
    ("Mock LOMR", [
        ("Simulated issuance", "October 30, 2026. Case SYN-BC-001."),
        ("Simulated effective date", "December 1, 2026. The example review date is November 15, 2026."),
    ]),
]


def write_pdf(path, pages):
    doc = Canvas(str(path), pagesize=(612, 792), invariant=1)
    doc.setTitle(pages[0][0] + " | Synthetic MT-2 exercise")
    style = ParagraphStyle("Body", fontName="Helvetica", fontSize=11, leading=16, alignment=TA_LEFT)
    for number, (title, paragraphs) in enumerate(pages, 1):
        doc.setFillColor(colors.HexColor("#203B53"))
        doc.rect(0, 746, 612, 46, stroke=0, fill=1)
        doc.setFillColor(colors.white)
        doc.setFont("Helvetica-Bold", 11)
        doc.drawString(48, 765, f"SYNTHETIC RESEARCH EXERCISE  /  {CASE_ID}")
        doc.setFillColor(colors.HexColor("#152B3D"))
        doc.setFont("Helvetica-Bold", 23)
        y = 706
        for line in simpleSplit(title, "Helvetica-Bold", 23, 516):
            doc.drawString(48, y, line)
            y -= 27
        y -= 3
        for heading, body in paragraphs:
            doc.setFont("Helvetica-Bold", 12)
            doc.drawString(48, y, heading)
            para = Paragraph(body, style)
            _, height = para.wrap(516, 650)
            y -= height + 8
            para.drawOn(doc, 48, y)
            y -= 29
        if y < 65:
            raise ValueError(f"Exercise page {number} overflows")
        doc.setStrokeColor(colors.HexColor("#CFD9E0"))
        doc.line(48, 49, 564, 49)
        doc.setFillColor(colors.HexColor("#334B5E"))
        doc.setFont("Helvetica", 9)
        doc.drawString(48, 31, "Fictional data and exercise records")
        doc.drawRightString(564, 31, f"{number} / {len(pages)}")
        doc.showPage()
    doc.save()


def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_profiles(path, later=False):
    fields = ("section", "condition", "run_id", "event", "flow_cfs", "datum", "unit", "water_surface")
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(fields)
        for section, (_, effective, pre, project) in STATIONS.items():
            for condition, run, wse in (
                ("effective_fis", "FIS-EFF", effective),
                ("pre_project", "P-01", pre),
                ("post_project", "P-04", project) if later else ("proposed", "P-02", project),
            ):
                writer.writerow((section, condition, run, "base_flood", "2500", "NAVD88", "ft", wse))


def feature(kind, coords, **properties):
    return {"type": "Feature", "properties": properties, "geometry": {"type": kind, "coordinates": coords}}


def polygon(points):
    return feature("Polygon", [points + [points[0]]], synthetic=1)


def make_gpkg(path):
    x, y = 500000, 4300000
    effective = [(x - 30, y), (x + 30, y), (x + 30, y + 1000), (x - 30, y + 1000)]
    revised = [
        (x - 30, y), (x + 30, y), (x + 30, y + 300), (x + 42, y + 500),
        (x + 30, y + 700), (x + 30, y + 1000), (x - 30, y + 1000),
        (x - 30, y + 700), (x - 35, y + 500), (x - 30, y + 300),
    ]
    layers = {
        "effective_floodway": [polygon(effective)],
        "revised_floodway": [polygon(revised)],
        "revision_limits": [polygon([(x - 80, y), (x + 80, y), (x + 80, y + 1000), (x - 80, y + 1000)])],
        "bridge": [feature("Point", [x, y + 500], synthetic=1)],
        "cross_sections": [
            feature("LineString", [[x - 75, y + station], [x + 75, y + station]], section=section)
            for section, station in zip(STATIONS, (1000, 500, 0), strict=True)
        ],
    }
    with tempfile.TemporaryDirectory(dir=path.parent) as folder:
        temp = Path(folder)
        output = temp / path.name
        gdal_env = {**os.environ, "OGR_CURRENT_DATE": "2026-01-01T00:00:00.000Z"}
        for index, (name, features) in enumerate(layers.items()):
            source = temp / (name + ".geojson")
            dump(source, {"type": "FeatureCollection", "features": features})
            command = ["ogr2ogr", "-f", "GPKG"]
            if index:
                command.append("-update")
            command += [str(output), str(source), "-a_srs", "EPSG:26915", "-nln", name]
            subprocess.run(command, check=True, env=gdal_env)
        output.replace(path)


def item(eid, role, name, locator, page=None):
    path = ASSETS / name
    record = {
        "id": eid, "role": role, "path": path.relative_to(CASE).as_posix(), "locator": locator,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }
    if page is not None:
        record["page"] = page
    return record


def evidence_index():
    main = "bridge_channel_packet.pdf"
    return [
        item("E-CASE", "case_narrative", main, "Project and flooding source", 1),
        item("E-F1", "form_1", main, "Form 1 exercise record", 2),
        item("E-F2", "form_2", main, "Form 2 exercise record", 3),
        item("E-F3C", "form_3_c", main, "Form 3 Section C exercise record", 4),
        item("E-DESIGN", "design_plans", main, "Design plans and cross-section references", 5),
        item("E-BASELINE", "effective_mapping", main, "Effective map and FIS profile references", 5),
        item("E-REPORT", "hydraulic_report", main, "Map provenance declaration", 6),
        item("E-FEE", "fee_or_exemption", main, "Fee or exemption record", 7),
        item("E-ALT", "alternatives", main, "Alternatives record", 7),
        item("E-NOTICE-IND", "individual_legal_notice", main, "Individual notice register", 7),
        item("E-NOTICE-COM", "community_floodway_notice", main, "Community floodway notice", 7),
        item("E-NOSTR", "no_structure_certification_record", main, "Mock structure certification record", 7),
        item("E-PROFILES", "profile_table", "profiles.csv", "Matched 1% annual-chance exercise profiles"),
        item("E-GPKG", "floodway_geopackage", "bridge_channel.gpkg", "Layer revised_floodway"),
        item("E-MAP", "map_metadata", "map_manifest.json", "run_id for revised_floodway"),
        item("E-MODELS", "model_register", "model_register.json", "Declared model plans"),
    ]


def fact(value, *evidence):
    return {"value": value, "evidence": list(evidence)}


def make_manifests():
    facts = {key: fact(True, "E-CASE") for key in (
        "bridge_replacement", "channelization", "water_surface_elevations_revised", "hydraulics_only",
        "bfe_change_requested", "floodway_change_requested", "adopted_floodway_encroachment", "bfe_increase_in_community",
    )}
    facts.update(
        channel_sediment_affects_hydraulics=fact(True, "E-F3C"),
        bridge_sediment_affects_hydraulics=fact(True, "E-F3C"),
        state_has_floodway_jurisdiction=fact(False, "E-CASE"),
        other_community_impacted=fact(False, "E-CASE"),
        project_completed=fact(False, "E-CASE"),
        prior_conditional_approval_verified=fact(False, "E-CASE"),
    )
    dump(CASE / "reviewer_facts.json", facts)
    report = {"layer": "revised_floodway", "run_id": "FW-03", "evidence_id": "E-REPORT"}
    data = {
        "schema_version": 1, "synthetic": True, "case_id": CASE_ID, "submission_id": "CLOMR-01",
        "request_type": "CLOMR", "as_of": "2026-06-15", "flooding_source": "Example River",
        "reach": "Demonstration Reach", "community": "Example Borough", "effective_panel": "SYN0001A",
        "facts_file": "reviewer_facts.json", "comparison_sections": {key: values[0] for key, values in STATIONS.items()},
        "declared_floodway_run": report, "actions": [], "evidence": evidence_index(),
    }
    dump(CASE / "manifest.json", data)

    extra = [
        item("E-F3B", "form_3_b", "control_supplement.pdf", "Form 3 Section B exercise record", 1),
        item("E-F3F", "form_3_f", "control_supplement.pdf", "Form 3 Section F exercise record", 2),
    ]
    control_files = [entry for entry in data["evidence"] if entry["id"] != "E-MAP"] + extra + [
        item("E-MAP", "map_metadata", "map_manifest_control.json", "run_id for revised_floodway")
    ]
    control = {**data, "submission_id": "CLOMR-02-CONTROL", "predecessor": "CLOMR-01", "evidence": control_files}
    dump(CASE / "control.json", control)

    later_pdf = "mock_later_lomr.pdf"
    later_files = [entry for entry in control_files if entry["role"] not in {
        "form_1", "form_2", "hydraulic_report", "profile_table", "map_metadata",
    }] + [
        item("E-CLOMR", "clomr_mock_letter", later_pdf, "Mock conditional letter", 1),
        item("E-ORD", "ordinance_evidence", later_pdf, "Simulated ordinance evidence and transmittal", 2),
        item("E-F1", "form_1", later_pdf, "Post-project Form 1 exercise record", 3),
        item("E-F2", "form_2", later_pdf, "Post-project Form 2 exercise record", 3),
        item("E-ASB", "as_built_certifications", later_pdf, "Mock as-built record", 3),
        item("E-REPORT", "hydraulic_report", later_pdf, "As-built map provenance declaration", 3),
        item("E-PROFILES", "profile_table", "profiles_as_built.csv", "Matched post-project exercise profiles"),
        item("E-MAP", "map_metadata", "map_manifest_as_built.json", "run_id for revised_floodway"),
        item("E-LOMR", "lomr_mock_letter", later_pdf, "Mock final letter and effective date", 4),
    ]
    dump(CASE / "reviewer_facts_as_built.json", {
        **facts, "project_completed": fact(True, "E-ASB"),
        "prior_conditional_approval_verified": fact(True, "E-CLOMR"),
    })
    dump(CASE / "later-lomr.json", {
        **data, "submission_id": "LOMR-01", "predecessor": "CLOMR-02-CONTROL", "request_type": "LOMR",
        "as_of": "2026-11-15", "facts_file": "reviewer_facts_as_built.json",
        "declared_floodway_run": {**report, "run_id": "FW-04"},
        "actions": [
            {"case_id": CASE_ID, "kind": "CLOMR", "issue_date": "2026-07-01", "verified": True, "evidence_id": "E-CLOMR"},
            {
                "case_id": CASE_ID, "kind": "LOMR", "issue_date": "2026-10-30",
                "effective_date": "2026-12-01", "verified": True, "evidence_id": "E-LOMR",
            },
        ],
        "evidence": later_files,
    })


def main():
    ASSETS.mkdir(parents=True, exist_ok=True)
    write_pdf(ASSETS / "bridge_channel_packet.pdf", PACKET)
    write_pdf(ASSETS / "control_supplement.pdf", SUPPLEMENT)
    write_pdf(ASSETS / "mock_later_lomr.pdf", LATER)
    write_profiles(ASSETS / "profiles.csv")
    write_profiles(ASSETS / "profiles_as_built.csv", later=True)
    make_gpkg(ASSETS / "bridge_channel.gpkg")
    for name, run in (
        ("map_manifest.json", "FW-02"), ("map_manifest_control.json", "FW-03"),
        ("map_manifest_as_built.json", "FW-04"),
    ):
        dump(ASSETS / name, {
            "dataset": "evidence/bridge_channel.gpkg", "layer": "revised_floodway", "run_id": run,
            "terrain_id": "TERRAIN-SYN-01", "horizontal_crs": "EPSG:26915", "synthetic": True,
        })
    dump(ASSETS / "model_register.json", {
        "synthetic": True, "native_files_included": False,
        "plans": {
            "FIS-EFF": "Effective FIS profile", "D-01": "Duplicate effective reference",
            "P-01": "Pre-project base flood", "P-02": "Proposed base flood", "P-04": "Post-project base flood",
            "FW-02": "Earlier design floodway", "FW-03": "Proposed floodway", "FW-04": "As-built floodway",
        },
    })
    make_manifests()


if __name__ == "__main__":
    main()

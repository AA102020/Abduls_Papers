"""Compare normalized synthetic profile values and declared run provenance."""

import csv
import io
import json
from decimal import Decimal, InvalidOperation


PROFILE_COLUMNS = {
    "section", "condition", "run_id", "event", "flow_cfs", "datum", "unit", "water_surface",
}


def delta_text(a, b):
    return format(a - b, "f")


def _parsed_profile(data):
    reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline=""))
    if not PROFILE_COLUMNS.issubset(reader.fieldnames or []):
        raise ValueError("Normalized profile table is missing required columns")
    indexed = {}
    for lineno, row in enumerate(reader, 2):
        if row.get(None) or any(row.get(field) is None for field in PROFILE_COLUMNS):
            raise ValueError(f"Malformed profile row at CSV line {lineno}")
        key = (row["section"], row["condition"])
        if key in indexed:
            raise ValueError(f"Duplicate profile station and condition at CSV line {lineno}")
        row["line"] = lineno
        indexed[key] = row
    return indexed


def _comparable(rows):
    if any(not row["datum"].strip() or not row["run_id"].strip() for row in rows):
        return False
    if len({row["datum"].strip().casefold() for row in rows}) != 1:
        return False
    if any(row["unit"] != "ft" or row["event"] != "base_flood" for row in rows):
        return False
    flows = [Decimal(row["flow_cfs"]) for row in rows]
    return all(flow.is_finite() and flow > 0 for flow in flows) and len(set(flows)) == 1


def compare_profiles(data, sections, project_condition):
    """Return checked differences only where matched source rows are comparable."""
    indexed = _parsed_profile(data)
    comparisons = []
    for section, place in sections.items():
        conditions = ("effective_fis", "pre_project", project_condition)
        rows = [indexed.get((section, condition)) for condition in conditions]
        item = {"section": section, "location": place, "status": "unchecked"}
        if any(row is None for row in rows):
            item["reason"] = "A required condition is absent from the profile table."
        else:
            item["sources"] = [
                {
                    "condition": row["condition"], "line": row["line"], "run_id": row["run_id"],
                    "datum": row["datum"], "unit": row["unit"], "event": row["event"],
                    "flow_cfs": row["flow_cfs"], "water_surface": row["water_surface"],
                }
                for row in rows
            ]
            try:
                if not _comparable(rows):
                    raise ValueError("Profile rows need matching base-flood discharge, units and vertical datum.")
                fis, pre, project = [Decimal(row["water_surface"]) for row in rows]
                if not all(value.is_finite() for value in (fis, pre, project)):
                    raise ValueError("Water-surface elevation must be finite.")
                item.update(
                    status="compared", datum=rows[0]["datum"],
                    project_minus_pre=delta_text(project, pre), project_minus_fis=delta_text(project, fis),
                )
            except (InvalidOperation, ValueError) as exc:
                item.update(status="conflicting", reason=str(exc) or "Water-surface or flow value is invalid.")
        comparisons.append(item)
    return comparisons


def compare_floodway_claim(package):
    report = package.manifest.get("declared_floodway_run")
    map_refs = package.get_evidence("map_metadata")
    maps = package.get_evidence("floodway_geopackage")
    if not report or len(map_refs) != 1 or len(maps) != 1:
        return None
    page = package.evidence.get(report.get("evidence_id"))
    if page is None or page.role != "hydraulic_report":
        return None
    metadata = json.loads(map_refs[0].data)
    if not isinstance(metadata, dict):
        return None
    same_product = (
        report.get("layer") == metadata.get("layer") == "revised_floodway"
        and metadata.get("dataset") == maps[0].path
    )
    if not same_product or not all(isinstance(x, str) and x.strip() for x in (report.get("run_id"), metadata.get("run_id"), metadata.get("terrain_id"))):
        return None
    return {
        "layer": report["layer"], "report": report["run_id"], "map": metadata["run_id"],
        "terrain_id": metadata["terrain_id"], "references": [page.reference(), map_refs[0].reference()],
    }

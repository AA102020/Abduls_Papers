"""Evaluate the versioned rule table against a verified case inventory."""

import json
from datetime import date
from pathlib import Path

from . import __version__
from .case import checksum
from .engineering import compare_floodway_claim, compare_profiles


def _alternatives(when):
    return [when] if isinstance(when, dict) else when


def load_rules(path):
    data = Path(path).read_bytes()
    registry = json.loads(data)
    if registry.get("schema_version") != 1:
        raise ValueError("Unsupported decision table version")
    if not registry.get("ruleset_id") or not registry.get("rules"):
        raise ValueError("The decision table needs a name and at least one rule")
    seen = set()
    for rule in registry["rules"]:
        if rule["id"] in seen or rule["kind"] not in {"inventory", "map_run", "profiles"}:
            raise ValueError(f"Invalid or duplicate rule {rule['id']}")
        seen.add(rule["id"])
        alternatives = _alternatives(rule["when"])
        if not isinstance(alternatives, list) or not alternatives or not all(isinstance(group, dict) for group in alternatives):
            raise ValueError(f"Invalid trigger groups in {rule['id']}")
        for group in alternatives:
            for key, expected in group.items():
                if key == "request_type" and expected in ("CLOMR", "LOMR"):
                    continue
                if key not in registry["facts"] or type(expected) is not bool:
                    raise ValueError(f"Invalid trigger in {rule['id']}: {key}")
        if not rule["sources"] or any(key not in registry["sources"] for key in rule["sources"]):
            raise ValueError(f"Missing authority source in {rule['id']}")
    return registry, checksum(data)


def _trigger(package, when):
    groups = _alternatives(when)
    values = {key: package.get_fact(key) for group in groups for key in group}
    states = set()
    for group in groups:
        if any(values[key] is not None and values[key] != expected for key, expected in group.items()):
            states.add("does_not_apply")
        elif any(values[key] is None for key in group):
            states.add("unresolved")
        else:
            states.add("applies")
    return next(state for state in ("applies", "unresolved", "does_not_apply") if state in states), values


def _official_status(package):
    kind = package.manifest["request_type"]
    as_of = date.fromisoformat(package.manifest["as_of"])
    candidates = [
        action for action in package.manifest.get("actions", [])
        if action["kind"] == kind and action["verified"] and date.fromisoformat(action["issue_date"]) <= as_of
    ]
    if not candidates:
        return {"status": f"{kind.lower()}_requested", "as_of": str(as_of)}
    selected = max(candidates, key=lambda item: (date.fromisoformat(item["issue_date"]), item["evidence_id"]))
    if kind == "CLOMR":
        status = "clomr_conditional"
    elif date.fromisoformat(selected["effective_date"]) > as_of:
        status = "lomr_issued_scheduled"
    else:
        status = "lomr_effective"
    return {
        "status": status, "as_of": str(as_of), "issue_date": selected["issue_date"],
        "effective_date": selected.get("effective_date"),
        "evidence": package.evidence[selected["evidence_id"]].reference(), "synthetic": True,
    }


def _inventory(package, rule):
    by_role = {role: package.get_evidence(role) for role in rule["requires"]}
    missing = [role for role, evidence in by_role.items() if not evidence]
    refs = [item.reference() for items in by_role.values() for item in items]
    if missing:
        return "missing", refs, missing, "Required evidence is absent from this submission inventory."
    return "located", refs, [], "Evidence is on file for engineering or administrative review."


def _map_row(package):
    provenance = compare_floodway_claim(package)
    if provenance is None:
        return "unchecked", [], "A report citation and map manifest for the same layer are needed.", None
    refs = provenance["references"]
    if provenance["report"] != provenance["map"]:
        return "conflicting", refs, f"Report names {provenance['report']}. Layer manifest names {provenance['map']}.", provenance
    return "located", refs, f"Both records name {provenance['map']} for the revised floodway layer.", provenance


def _profiles_row(package):
    profiles = package.get_evidence("profile_table")
    if len(profiles) != 1:
        return "unchecked", [], "Provide one normalized table for the current submission.", []
    condition = "post_project" if package.manifest["request_type"] == "LOMR" else "proposed"
    refs = [profiles[0].reference()]
    try:
        sections = compare_profiles(profiles[0].data, package.manifest["comparison_sections"], condition)
    except (ValueError, UnicodeError) as exc:
        return "conflicting", refs, str(exc), []
    if any(section["status"] == "conflicting" for section in sections):
        return "conflicting", refs, "At least one cross section has incompatible or invalid values.", sections
    if any(section["status"] != "compared" for section in sections):
        return "unchecked", refs, "At least one cross section lacks a required condition.", sections
    return "located", refs, "Matched profiles have separately computed project-to-pre-project and project-to-FIS differences.", sections


def evaluate(package, registry, rules_digest):
    checklist = []
    qa = {"map_provenance": None, "profiles": []}
    for rule in registry["rules"]:
        applicability, confirmed = _trigger(package, rule["when"])
        evidence_status, references, missing, note = "unchecked", [], [], ""
        if applicability == "unresolved":
            note = "Confirm the triggering fact before assigning this check."
        elif applicability == "applies":
            if rule["kind"] == "map_run":
                evidence_status, references, note, qa["map_provenance"] = _map_row(package)
            elif rule["kind"] == "profiles":
                evidence_status, references, note, qa["profiles"] = _profiles_row(package)
            else:
                evidence_status, references, missing, note = _inventory(package, rule)

        checklist.append({
            "id": rule["id"], "title": rule["title"], "authority_type": rule["authority"],
            "applicability": applicability, "evidence_status": evidence_status,
            "sources": [registry["sources"][key] for key in rule["sources"]],
            "required_facts": rule["when"], "confirmed_facts": confirmed,
            "trigger_evidence": package.evidence_for_facts(confirmed),
            "expected_roles": rule["requires"], "missing_roles": missing, "evidence": references,
            "note": note,
            "next_action": rule["action"] if applicability == "applies" and evidence_status != "located" else (
                "Resolve the case fact and rerun the checklist." if applicability == "unresolved" else ""
            ),
        })
    findings = [
        row for row in checklist if row["applicability"] == "unresolved"
        or (row["applicability"] == "applies" and row["evidence_status"] != "located")
    ]
    case_keys = ("case_id", "submission_id", "request_type", "flooding_source", "reach", "community", "effective_panel")
    return {
        "engine_version": __version__, "case": {key: package.manifest[key] for key in case_keys},
        "snapshot_id": package.snapshot_id,
        "ruleset": {"id": registry["ruleset_id"], "sha256": rules_digest},
        "synthetic": True, "application": _official_status(package), "facts": package.facts,
        "checklist": checklist, "findings": findings, "qa": qa,
    }

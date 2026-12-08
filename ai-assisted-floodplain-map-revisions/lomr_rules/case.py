"""Load an immutable evidence inventory and manually confirmed facts."""

import hashlib
import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path, PurePosixPath


def read_object(path):
    with path.open(encoding="utf-8") as stream:
        value = json.load(stream)
    if not isinstance(value, dict):
        raise ValueError(f"{path.name} must contain a JSON object")
    return value


def canonical_json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def checksum(data):
    return hashlib.sha256(data).hexdigest()


@dataclass(frozen=True)
class Evidence:
    id: str
    role: str
    path: str
    locator: str
    page: int | None
    sha256: str
    data: bytes

    def reference(self):
        return {
            "id": self.id, "role": self.role, "path": self.path, "page": self.page,
            "locator": self.locator, "sha256": self.sha256,
        }


@dataclass(frozen=True)
class CasePackage:
    root: Path
    manifest: dict
    facts: dict
    evidence: dict[str, Evidence]

    @property
    def snapshot_id(self):
        return checksum(canonical_json({"manifest": self.manifest, "facts": self.facts}).encode())

    def get_fact(self, key):
        if key == "request_type":
            return self.manifest["request_type"]
        return self.facts.get(key, {}).get("value")

    def get_evidence(self, role):
        return [item for item in self.evidence.values() if item.role == role]

    def evidence_for_facts(self, keys):
        ids = dict.fromkeys(ref for key in keys for ref in self.facts.get(key, {}).get("evidence", []))
        return [self.evidence[ref].reference() for ref in ids]


def within(root, relative_path):
    if not isinstance(relative_path, str) or "\\" in relative_path or ":" in relative_path:
        raise ValueError("Package paths must be relative POSIX paths")
    rel = PurePosixPath(relative_path)
    if relative_path in ("", ".") or rel.is_absolute() or ".." in rel.parts:
        raise ValueError(f"Invalid package path: {relative_path}")
    resolved = (root / rel).resolve()
    if not resolved.is_relative_to(root):
        raise ValueError(f"Path escapes package: {relative_path}")
    return resolved


def load_package(manifest_path, facts_path=None, *, manual_facts=None):
    manifest_path = Path(manifest_path).resolve()
    root = manifest_path.parent
    manifest = read_object(manifest_path)
    if manifest.get("schema_version") != 1 or manifest.get("synthetic") is not True:
        raise ValueError("v0.1 accepts only manifest schema 1 synthetic research packages")
    for key in ("case_id", "submission_id", "flooding_source", "community", "reach", "effective_panel"):
        if not isinstance(manifest.get(key), str) or not manifest[key].strip():
            raise ValueError(f"Manifest field {key} must be a nonempty string")
    if manifest.get("request_type") not in {"CLOMR", "LOMR"}:
        raise ValueError("Request type must be CLOMR or LOMR")
    date.fromisoformat(manifest["as_of"])
    sections = manifest["comparison_sections"]
    if set(sections.values()) != {"upstream limit", "bridge", "downstream limit"}:
        raise ValueError("The manifest must identify the bridge and both revision limits")
    if len(sections) != 3:
        raise ValueError("Expected one cross section at each comparison location")

    evidence = {}
    for entry in manifest["evidence"]:
        eid = entry["id"]
        if not isinstance(eid, str) or not eid or eid in evidence:
            raise ValueError(f"Invalid or duplicated evidence ID: {eid}")
        if not all(isinstance(entry.get(key), str) and entry[key].strip() for key in ("role", "locator")):
            raise ValueError(f"Evidence {eid} needs a role and source locator")
        page = entry.get("page")
        if page is not None and (type(page) is not int or page < 1 or not entry["path"].endswith(".pdf")):
            raise ValueError(f"Invalid PDF page for evidence {eid}")
        data = within(root, entry["path"]).read_bytes()
        if checksum(data) != entry["sha256"]:
            raise ValueError(f"Evidence {eid} does not match its SHA-256 digest")
        evidence[eid] = Evidence(eid, entry["role"], entry["path"], entry["locator"], page, entry["sha256"], data)

    if facts_path is not None and manual_facts is not None:
        raise ValueError("Choose either a facts file or manual fact values")
    if manual_facts is None:
        facts_file = Path(facts_path) if facts_path else within(root, manifest["facts_file"])
        facts = read_object(facts_file)
    else:
        facts = json.loads(canonical_json(manual_facts))
    for key, fact in facts.items():
        value = fact.get("value") if isinstance(fact, dict) else None
        if not isinstance(fact, dict) or "value" not in fact or (value is not None and type(value) is not bool):
            raise ValueError(f"Fact {key} must have a true, false, or null value")
        refs = fact.get("evidence")
        if not isinstance(refs, list) or not all(isinstance(ref, str) and ref in evidence for ref in refs):
            raise ValueError(f"Fact {key} contains an unknown or invalid evidence ID")
        if value is not None and not refs:
            raise ValueError(f"Confirmed fact {key} needs at least one source")
        if key == "request_type":
            raise ValueError("Request type is a manifest field")

    _validate_actions(manifest, evidence)
    return CasePackage(root, manifest, facts, evidence)


def _validate_actions(manifest, evidence):
    for action in manifest.get("actions", []):
        role = {"CLOMR": "clomr_mock_letter", "LOMR": "lomr_mock_letter"}.get(action.get("kind"))
        letter = evidence.get(action.get("evidence_id"))
        if not role or letter is None or letter.role != role or action.get("case_id") != manifest["case_id"]:
            raise ValueError("Action must cite a matching mock determination for this case")
        if type(action.get("verified")) is not bool:
            raise ValueError("Mock action must record a verified flag")
        issue = date.fromisoformat(action["issue_date"])
        effective = action.get("effective_date")
        if role == "clomr_mock_letter" and effective:
            raise ValueError("A CLOMR exercise letter cannot set a map effective date")
        if role == "lomr_mock_letter" and action["verified"]:
            if not effective or date.fromisoformat(effective) < issue:
                raise ValueError("A verified LOMR exercise letter needs a valid effective date")

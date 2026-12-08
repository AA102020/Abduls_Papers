import csv
import io
import json
import shutil
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from lomr_rules.__main__ import FIXTURE, PROJECT, RULES, main
from lomr_rules.archive import save_review
from lomr_rules.case import checksum, load_package
from lomr_rules.engine import evaluate, load_rules
from lomr_rules.report import render_csv, render_html, write_reports


class RulesOnlyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry, cls.digest = load_rules(RULES)
        cls.oracle = json.loads((FIXTURE / "expected_findings.json").read_text(encoding="utf-8"))["cases"]

    def review(self, package):
        return evaluate(package, self.registry, self.digest)

    def mutable_fixture(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        target = Path(temp.name) / "fixture"
        shutil.copytree(FIXTURE, target)
        return target

    def test_three_cases_match_independent_expected_findings(self):
        for name, expected in self.oracle.items():
            with self.subTest(name=name):
                result = self.review(load_package(FIXTURE / name))
                actual = {row["id"]: row["evidence_status"] for row in result["findings"]}
                self.assertEqual(actual, expected["findings"])
                self.assertEqual(result["application"]["status"], expected["application_status"])
                for key, value in expected.get("map_claims", {}).items():
                    self.assertEqual(result["qa"]["map_provenance"][key], value)

    def test_baseline_checklist_roles_and_trigger_evidence(self):
        package = load_package(FIXTURE / "manifest.json")
        rows = {row["id"]: row for row in self.review(package)["checklist"]}
        expected = self.oracle["manifest.json"]
        for key, pair in expected["baseline_checklist"].items():
            self.assertEqual([rows[key]["applicability"], rows[key]["evidence_status"]], pair)
        for key, roles in expected["missing_roles"].items():
            self.assertEqual(rows[key]["missing_roles"], roles)
        self.assertEqual(rows["FORM-3B"]["trigger_evidence"][0]["page"], 1)
        self.assertEqual({ref["page"] for ref in rows["FORM-3F"]["trigger_evidence"]}, {1, 4})

    def test_two_hydraulic_comparisons_and_station_locators(self):
        result = self.review(load_package(FIXTURE / "manifest.json"))
        expected = self.oracle["manifest.json"]["profile_differences_ft"]
        actual = {row["section"]: row for row in result["qa"]["profiles"]}
        self.assertEqual(set(actual), set(expected))
        for station, values in expected.items():
            for key, value in values.items():
                self.assertEqual(actual[station][key], value)
            self.assertEqual(len(actual[station]["sources"]), 3)
            self.assertGreater(actual[station]["sources"][0]["line"], 1)

    def test_unknown_sediment_is_unresolved_and_does_not_claim_missing(self):
        path = FIXTURE / "manifest.json"
        facts = load_package(path).facts
        for structure in ("channel", "bridge"):
            facts[f"{structure}_sediment_affects_hydraulics"] = {"value": None, "evidence": []}
        rows = {row["id"]: row for row in self.review(load_package(path, manual_facts=facts))["checklist"]}
        for check in ("FORM-3F", "SEDIMENT-EXPLANATION-B", "SEDIMENT-EXPLANATION-C"):
            self.assertEqual(rows[check]["applicability"], "unresolved")
            self.assertEqual(rows[check]["evidence_status"], "unchecked")

    def test_mixed_sediment_responses_trigger_f_and_the_corresponding_explanation(self):
        path = FIXTURE / "manifest.json"
        facts = load_package(path).facts
        facts["bridge_sediment_affects_hydraulics"] = {"value": False, "evidence": ["E-F3C"]}
        rows = {row["id"]: row for row in self.review(load_package(path, manual_facts=facts))["checklist"]}
        self.assertEqual(rows["FORM-3F"]["missing_roles"], ["form_3_f"])
        self.assertEqual(rows["SEDIMENT-EXPLANATION-B"]["applicability"], "does_not_apply")
        self.assertEqual(rows["SEDIMENT-EXPLANATION-C"]["missing_roles"], ["bridge_sediment_explanation"])

    def test_missing_datum_withholds_only_the_unmatched_comparison(self):
        root = self.mutable_fixture()
        manifest_file = root / "manifest.json"
        manifest = json.loads(manifest_file.read_text())
        profile = next(row for row in manifest["evidence"] if row["id"] == "E-PROFILES")
        path = root / profile["path"]
        data = path.read_text()
        data = data.replace("XS-B,proposed,P-02,base_flood,2500,NAVD88,", "XS-B,proposed,P-02,base_flood,2500,,")
        path.write_text(data)
        profile["sha256"] = checksum(path.read_bytes())
        manifest_file.write_text(json.dumps(manifest))
        result = self.review(load_package(manifest_file))
        comparisons = {row["section"]: row for row in result["qa"]["profiles"]}
        self.assertEqual(comparisons["XS-B"]["status"], "conflicting")
        self.assertNotIn("project_minus_pre", comparisons["XS-B"])
        self.assertEqual(comparisons["XS-U"]["project_minus_pre"], "0.03")
        self.assertIn("QA-PROFILES", {row["id"] for row in result["findings"]})

    def test_tampered_evidence_rejected_at_intake(self):
        root = self.mutable_fixture()
        with (root / "evidence" / "profiles.csv").open("ab") as stream:
            stream.write(b"\n")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            load_package(root / "manifest.json")

    def test_manual_confirmations_require_source_evidence(self):
        path = FIXTURE / "manifest.json"
        facts = load_package(path).facts
        facts["channelization"] = {"value": True, "evidence": []}
        with self.assertRaisesRegex(ValueError, "at least one source"):
            load_package(path, manual_facts=facts)

    def test_follow_up_ordinance_and_as_built_are_located(self):
        result = self.review(load_package(FIXTURE / "later-lomr.json"))
        rows = {row["id"]: row for row in result["checklist"]}
        self.assertEqual(rows["CLOMR-ORDINANCE"]["evidence_status"], "located")
        self.assertEqual(rows["AS-BUILT"]["evidence_status"], "located")
        self.assertEqual(result["application"]["effective_date"], self.oracle["later-lomr.json"]["expected_effective_date"])

    def test_simulated_final_letter_effective_only_on_its_date(self):
        root = self.mutable_fixture()
        path = root / "later-lomr.json"
        manifest = json.loads(path.read_text())
        manifest["as_of"] = "2026-12-01"
        path.write_text(json.dumps(manifest))
        self.assertEqual(self.review(load_package(path))["application"]["status"], "lomr_effective")
        manifest["actions"][1]["verified"] = False
        path.write_text(json.dumps(manifest))
        self.assertEqual(self.review(load_package(path))["application"]["status"], "lomr_requested")

    def test_archiving_repeated_intake_and_changed_inventory(self):
        first = load_package(FIXTURE / "manifest.json")
        second = load_package(FIXTURE / "control.json")
        self.assertNotEqual(first.snapshot_id, second.snapshot_id)
        with tempfile.TemporaryDirectory() as temp:
            archive = Path(temp) / "history.sqlite"
            for package in (first, first, second):
                save_review(archive, package, self.review(package))
            with closing(sqlite3.connect(archive)) as db:
                self.assertEqual(db.execute("SELECT count(*) FROM snapshot").fetchone()[0], 2)
                self.assertEqual(db.execute("SELECT count(*) FROM review").fetchone()[0], 2)
                hashes = {item.sha256 for package in (first, second) for item in package.evidence.values()}
                self.assertEqual(db.execute("SELECT count(*) FROM artifact").fetchone()[0], len(hashes))
                old_record = db.execute("SELECT result FROM review WHERE snapshot_id = ?", (first.snapshot_id,)).fetchone()[0]
                self.assertEqual(len(json.loads(old_record)["findings"]), 4)

    def test_portable_output_matches_runtime_and_evidence_links(self):
        package = load_package(FIXTURE / "manifest.json")
        result = self.review(package)
        report = render_html(result, package.root, PROJECT / "results")
        self.assertIn("../fixtures/bridge-channel/evidence/bridge_channel_packet.pdf#page=6", report)
        self.assertIn("Report names FW-03. Layer manifest names FW-02.", report)
        rows = list(csv.DictReader(io.StringIO(render_csv(result, package.root, PROJECT / "results"))))
        self.assertEqual(len(rows), 18)
        self.assertEqual(json.loads((PROJECT / "results" / "review.json").read_text(encoding="utf-8")), result)
        with tempfile.TemporaryDirectory() as folder:
            outputs = write_reports(folder, result, package.root)
            self.assertEqual({path.name for path in outputs}, {"review.json", "review.html", "findings.md", "checklist.csv"})

    def test_geopackage_has_needed_layers_and_crs(self):
        path = FIXTURE / "evidence" / "bridge_channel.gpkg"
        with closing(sqlite3.connect(path)) as db:
            layers = dict(db.execute("SELECT table_name, srs_id FROM gpkg_contents"))
            self.assertEqual(set(layers), {"effective_floodway", "revised_floodway", "revision_limits", "bridge", "cross_sections"})
            self.assertEqual(set(layers.values()), {26915})
            self.assertEqual(db.execute("SELECT count(*) FROM cross_sections").fetchone()[0], 3)

    def test_cli_writes_a_review_for_later_submission(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            main(["--manifest", str(FIXTURE / "later-lomr.json"), "--out", str(out), "--archive", str(out / "run.sqlite")])
            result = json.loads((out / "review.json").read_text(encoding="utf-8"))
            self.assertEqual(result["application"]["status"], "lomr_issued_scheduled")


if __name__ == "__main__":
    unittest.main()

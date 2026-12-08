"""Preserve reproducible review snapshots in a local SQLite archive."""

import sqlite3
from contextlib import closing
from pathlib import Path

from .case import canonical_json


SCHEMA = """
CREATE TABLE IF NOT EXISTS artifact (
    sha256 TEXT PRIMARY KEY, body BLOB NOT NULL
);
CREATE TABLE IF NOT EXISTS snapshot (
    id TEXT PRIMARY KEY, case_id TEXT NOT NULL, submission_id TEXT NOT NULL,
    manifest TEXT NOT NULL, facts TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS snapshot_evidence (
    snapshot_id TEXT NOT NULL REFERENCES snapshot(id),
    evidence_id TEXT NOT NULL, sha256 TEXT NOT NULL REFERENCES artifact(sha256),
    PRIMARY KEY (snapshot_id, evidence_id)
);
CREATE TABLE IF NOT EXISTS review (
    snapshot_id TEXT NOT NULL REFERENCES snapshot(id),
    rules_sha256 TEXT NOT NULL, engine_version TEXT NOT NULL, result TEXT NOT NULL,
    PRIMARY KEY (snapshot_id, rules_sha256, engine_version)
);
"""


def save_review(path, package, result):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    snap = result["snapshot_id"]
    with closing(sqlite3.connect(path)) as db:
        db.execute("PRAGMA foreign_keys = ON")
        db.executescript(SCHEMA)
        with db:
            db.execute(
                "INSERT OR IGNORE INTO snapshot VALUES (?, ?, ?, ?, ?)",
                (
                    snap, package.manifest["case_id"], package.manifest["submission_id"],
                    canonical_json(package.manifest), canonical_json(package.facts),
                ),
            )
            db.executemany(
                "INSERT OR IGNORE INTO artifact VALUES (?, ?)",
                ((item.sha256, item.data) for item in package.evidence.values()),
            )
            db.executemany(
                "INSERT OR IGNORE INTO snapshot_evidence VALUES (?, ?, ?)",
                ((snap, item.id, item.sha256) for item in package.evidence.values()),
            )
            db.execute(
                "INSERT OR IGNORE INTO review VALUES (?, ?, ?, ?)",
                (snap, result["ruleset"]["sha256"], result["engine_version"], canonical_json(result)),
            )

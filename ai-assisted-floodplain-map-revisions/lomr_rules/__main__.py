"""Run the reproducible rules-only review from a project checkout."""

import argparse
import json
import sqlite3
from pathlib import Path

from .archive import save_review
from .case import load_package
from .engine import evaluate, load_rules
from .report import write_reports


PROJECT = Path(__file__).resolve().parents[1]
FIXTURE = PROJECT / "fixtures" / "bridge-channel"
RULES = PROJECT / "rules" / "mt2_bridge_channel_v0_1.json"


def main(argv=None):
    parser = argparse.ArgumentParser(description="Run the synthetic MT-2 rules-only review.")
    parser.add_argument("--manifest", type=Path, default=FIXTURE / "manifest.json")
    parser.add_argument("--facts", type=Path, help="Use a manually prepared fact file for the selected inventory.")
    parser.add_argument("--rules", type=Path, default=RULES)
    parser.add_argument("--out", type=Path, default=PROJECT / ".review" / "current")
    parser.add_argument("--archive", type=Path, default=PROJECT / ".review" / "history.sqlite")
    args = parser.parse_args(argv)
    try:
        package = load_package(args.manifest, args.facts)
        registry, digest = load_rules(args.rules)
        review = evaluate(package, registry, digest)
        save_review(args.archive, package, review)
        outputs = write_reports(args.out, review, package.root)
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error) as exc:
        parser.exit(2, f"Could not run the review. {exc}\n")
    print(json.dumps({
        "case": review["case"]["case_id"], "submission": review["case"]["submission_id"],
        "status": review["application"]["status"], "checks": len(review["checklist"]),
        "findings": len(review["findings"]), "outputs": [str(path) for path in outputs],
    }, indent=2))


if __name__ == "__main__":
    main()

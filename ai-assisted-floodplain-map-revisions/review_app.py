"""Local reviewer fact entry and evidence inspection for the synthetic pilot."""

import json

import streamlit as st

from lomr_rules.__main__ import FIXTURE, PROJECT, RULES
from lomr_rules.archive import save_review
from lomr_rules.case import load_package
from lomr_rules.engine import evaluate, load_rules
from lomr_rules.report import render_csv


SCENARIOS = {
    "Bridge and channel discrepancy exercise": "manifest.json",
    "Corrected CLOMR control": "control.json",
    "Mock as-built LOMR follow-up": "later-lomr.json",
}
FACT_OPTIONS = {None: "Unresolved", True: "Confirmed yes", False: "Confirmed no"}


def main():
    st.set_page_config(page_title="LOMR Pro AI | MT-2 review", layout="wide")
    st.title("LOMR Pro AI")
    st.caption("Rules-only MT-2 review using synthetic research data")
    scenario = st.selectbox("Submission", SCENARIOS)
    manifest = FIXTURE / SCENARIOS[scenario]
    package = load_package(manifest)
    registry, digest = load_rules(RULES)
    review_key = f"review-{package.manifest['submission_id']}"
    st.write(f"{package.manifest['flooding_source']} · {package.manifest['reach']}")
    entry, output, sources = st.tabs(["Confirm case facts", "Checklist and findings", "Source evidence"])

    with entry:
        manual = {}
        with st.form(f"facts-{package.manifest['submission_id']}"):
            for key, question in registry["facts"].items():
                current = package.facts.get(key, {"value": None, "evidence": []})
                value_column, source_column = st.columns([2, 1])
                manual[key] = {
                    "value": value_column.selectbox(
                        question, list(FACT_OPTIONS), index=list(FACT_OPTIONS).index(current["value"]),
                        format_func=FACT_OPTIONS.__getitem__, key=f"{review_key}-fact-{key}",
                    ),
                    "evidence": source_column.multiselect(
                        "Evidence", list(package.evidence), default=current["evidence"],
                        format_func=lambda ref: f"{ref} {package.evidence[ref].locator}",
                        key=f"{review_key}-source-{key}",
                    ),
                }
            submitted = st.form_submit_button("Run and save review")
        if submitted:
            try:
                reviewed = load_package(manifest, manual_facts=manual)
            except ValueError as exc:
                st.error(str(exc))
            else:
                result = evaluate(reviewed, registry, digest)
                save_review(PROJECT / ".review" / "history.sqlite", reviewed, result)
                st.session_state[review_key] = result
                st.success("Review snapshot recorded.")

    review = st.session_state.get(review_key)
    if review is None:
        review = evaluate(package, registry, digest)

    with output:
        state = review["application"]
        st.write(f"**{len(review['findings'])} items for review** · {state['status'].replace('_', ' ').upper()}")
        st.caption(f"Review date {state['as_of']} · Snapshot {review['snapshot_id'][:12]}")
        if state.get("effective_date"):
            st.write(f"Simulated effective date **{state['effective_date']}**")
        st.dataframe([
            {
                "Check": row["id"], "Requirement": row["title"], "Applies": row["applicability"],
                "Evidence": row["evidence_status"], "Finding": row["note"], "Action": row["next_action"],
                "Source IDs": ", ".join(dict.fromkeys(ref["id"] for ref in row["trigger_evidence"] + row["evidence"])),
            }
            for row in review["checklist"]
        ], hide_index=True)
        st.subheader("Profile differences")
        st.table([
            {
                "Section": row["section"], "Location": row["location"],
                "Project minus pre-project (ft)": row.get("project_minus_pre", "Withheld"),
                "Project minus effective FIS (ft)": row.get("project_minus_fis", "Withheld"),
            }
            for row in review["qa"]["profiles"]
        ])
        csv_col, json_col = st.columns(2)
        csv_col.download_button("Download checklist CSV", render_csv(review, package.root, package.root),
                                file_name="checklist.csv", mime="text/csv")
        json_col.download_button("Download review JSON", json.dumps(review, indent=2, ensure_ascii=False),
                                 file_name="review.json", mime="application/json")

    with sources:
        for path in dict.fromkeys(item.path for item in package.evidence.values()):
            entries = [item for item in package.evidence.values() if item.path == path]
            first = entries[0]
            st.download_button(f"Download {path.split('/')[-1]}", first.data, file_name=path.split("/")[-1],
                               key=f"source-{first.id}")
            for item in entries:
                page_note = f" p. {item.page}" if item.page else ""
                st.caption(f"{item.id}{page_note} · {item.locator}")


if __name__ == "__main__":
    main()

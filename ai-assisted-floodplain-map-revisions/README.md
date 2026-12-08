# LOMR Pro AI v0.1

A rules-only MT-2 review prototype for the bridge replacement and channel modification in Section 8 of the [2005 Floodplain Management Association paper](https://github.com/AA102020/Abduls_Papers/blob/main/floodplain-map-revision-protocol/UC1965_Final_Updated_Version.pdf). The prototype takes a versioned synthetic submission and manually confirmed, source-linked facts. It generates a checklist, reports missing or conflicting evidence, and archives the submission and review in SQLite.

## Open the deliverables

| Deliverable | Contents |
| --- | --- |
| [Technical design](design/LOMR_Pro_AI_V0_1_Technical_Design.docx) | Architecture, case scope, data dictionary, build plan, and comparison with the 2005 paper. |
| [Synthetic MT-2 packet](fixtures/bridge-channel/evidence/bridge_channel_packet.pdf) | Text-readable exercise records for Forms 1 and 2, Form 3 Section C, plans, effective mapping, model references, and conditional supporting records. |
| [Complete fixture directory](fixtures/bridge-channel/) | Manifest, confirmed facts, profile CSV tables, five-layer GeoPackage, source exhibit register, corrected control, and simulated as-built follow-up. |
| [Decision table](rules/mt2_bridge_channel_v0_1.json) | Versioned conditions, expected evidence roles, and links to the governing sources. |
| [Expected findings](fixtures/bridge-channel/expected_findings.json) | The hand-specified test oracle for the three submissions. |
| [Generated checklist](results/checklist.csv) and [review report](results/review.html) | Baseline checklist, evidence links, findings, and hydraulic observations. The [findings summary](results/findings.md) is readable on GitHub. |
| [Corrected control](results/control/findings.md) and [LOMR follow-up](results/later-lomr/review.json) | Results after resolving the seeded discrepancies and after advancing the same project to its simulated as-built submission. |
| [Source code](lomr_rules/) and [tests](tests/) | Reproducible engine, report generator, archive, and verification suite. |

## What the case demonstrates

The synthetic CLOMR assumes one Zone AE reach, a previously modeled bridge, an adopted floodway, a modeled rise near the bridge, and unchanged base-flood discharge. The baseline yields 18 checks and four findings.

| Check | Baseline result |
| --- | --- |
| Form 3 Section B | Missing after the reviewer confirms channelization. |
| Form 3 Section F | Missing after the reviewer confirms that sediment affects hydraulics. Section B and Section C responses are tracked independently. |
| Revised floodway provenance | Conflict between hydraulic report run `FW-03` and the layer manifest’s `FW-02`. |
| Native hydraulic models | Missing. The fixture supplies normalized profiles, a model register, and schematic map layers. |

The matched bridge section rises by **0.18 ft** from pre-project to proposed conditions. The report shows project-to-pre-project and project-to-effective FIS differences at all three locations. The corrected control clears the three seeded discrepancies and still identifies the absent native models. The as-built follow-up shows an issued mock LOMR with a scheduled effective date of December 1, 2026, using a simulated review date of November 15, 2026.

The reported evidence statuses describe the exercise inventory. Engineers assess technical sufficiency and certification. The GeoPackage uses schematic coordinates and the exercise profile values are precomputed. Review status in the follow-up is simulated from the labeled mock letters.

## Run the baseline

Open a terminal in this paper folder. Python 3.12 runs the command-line review and tests using the standard library.

```text
python -m lomr_rules
python -m lomr_rules --manifest fixtures/bridge-channel/control.json --out .review/control
python -m lomr_rules --manifest fixtures/bridge-channel/later-lomr.json --out .review/later-lomr
python -m unittest discover -s tests -v
```

The first command writes `checklist.csv`, `findings.md`, `review.html`, and `review.json` under `.review/current/`. The local archive is `.review/history.sqlite`. It keeps hashed artifact bytes and immutable case snapshots. An unchanged intake is idempotent. Changed facts or inventory create a new snapshot. Pass `--facts path/to/facts.json` to review a different set of manually confirmed facts, using the evidence IDs in the selected manifest.

To use the reviewer form in a browser, install Streamlit and start it on the local workstation.

```text
python -m pip install -r requirements-ui.txt
python -m streamlit run review_app.py --server.address 127.0.0.1 --browser.gatherUsageStats false
```

Select a submission, confirm the facts and their source references, then click **Run and save review**. The app displays the checklist, profile comparisons and source IDs and provides CSV, JSON and evidence downloads. The checked-in report opens directly in a browser after downloading the folder with its fixture files.

## Rebuild the exercise files

Install ReportLab and make the GDAL `ogr2ogr` command available. Run `python scripts/build_fixtures.py` to recreate the PDFs, profile tables, GeoPackage and manifests. The independent expected findings remain in `expected_findings.json`. To regenerate the checked-in outputs, use the three commands below.

```text
python -m lomr_rules --out results
python -m lomr_rules --manifest fixtures/bridge-channel/control.json --out results/control
python -m lomr_rules --manifest fixtures/bridge-channel/later-lomr.json --out results/later-lomr
```

## Relationship to the 2005 paper

The original GIS protocol connected case requirements, hydraulic models and revised maps. This implementation runs one bridge-and-channel branch and records the triggering facts, matched model profiles, map provenance, and evidence gaps for each submission. The same decision table and expected findings can serve as the control when testing AI-assisted extraction.

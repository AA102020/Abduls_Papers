# Ancestral Compression V501

**Abdul A. Ahmed**

This research package contains the final paper, a standalone ODD protocol, the runnable NetLogo model, and everything needed to reproduce the tables and figures for the stated experiment.

## Files

| Location | Contents |
|:---|:---|
| `manuscript/Ancestral_Compression_Paper.pdf` | Final typeset article. The editable Word, Markdown, and LaTeX versions are in the same folder. |
| `protocol/ODD_Protocol_V501.pdf` | Full Overview, Design concepts, and Details model description. The editable Markdown and LaTeX are alongside it. |
| `model/Ancestral_Compression_V501.nlogo` | Frozen standalone model for NetLogo 6.4.0. |
| `model/V501_Experiments.xml` | BehaviorSpace experiment definitions used for the article. |
| `data/raw/` | Two compressed, complete BehaviorSpace result tables. The machine-specific model pathname in each header was replaced with its package-relative location. |
| `data/derived/` | Run summaries by census, 100 threshold probabilities at G78 for the two primary census definitions, analytical benchmarks, lifetime laws, age schedules, and a structured summary of counts and uncertainty. |
| `data/example/` | Full V501 export from seed 20261205, including the paternal network as a printable 17-by-11-inch SVG. |
| `figures/` | Article figures, with vector and raster versions of the analysis plots. |
| `analysis/` | Experiment runner, data analysis and plotting code, manuscript build, and verification checks. |
| `SHA256SUMS.txt` | File digests for this release. |

## Use the model interactively

1. Install [NetLogo 6.4.0](https://www.netlogo.org/downloads/archive/6.4.0/). Open the model from the `model` folder.
2. Click **Setup** and **Run / Pause**. To replicate the article illustration, use seed 20261205, mean sons 1.017966766083255, G100, year 4,250, and **Target birth cohort** as the analysis group.
3. The descendant-share slider asks whether one paternal ancestor accounts for **at least** the selected 1–100% of the census. The strict-majority readout separately requires more than half.
4. **Export results** saves the pedigree, ancestry, counts, benchmark, and SVG. The included paper experiment uses the external XML file and its 256-run specification for each of the two mean fertility settings.

## Reproduce the paper

Run these commands from the extracted package root. Python 3.12 and the package versions pinned below were used to build the supplied analysis.

```powershell
python -m pip install -r analysis/requirements.txt
python analysis/analyze.py
python analysis/verify.py
```

This reads the archived BehaviorSpace outputs and rebuilds the statistics and Figures 1–3. Figure 4 comes from the included V501 network SVG. Inkscape can render its supplied PNG with `inkscape data/example/seed_20261205-network.svg --export-type=png --export-width=1800 --export-filename=figures/figure_4_paternal_network.png`.

To rerun all 512 simulations on Windows, supply the location of the console launcher in your installation.

```powershell
python analysis/run_experiments.py --launcher "C:/Program Files/NetLogo 6.4.0/NetLogo_Console.exe" --threads 4
python analysis/analyze.py --raw reproduction/raw --output reproduction/derived --figures reproduction/figures
```

On Linux, pass the location of `netlogo-headless.sh`. On macOS or other installations offering the console launcher, pass the full path to `NetLogo_Console`. The runner adds `--headless` for console launchers and passes the same XML and headless commands to the model. The package retains the original data alongside the new experiment outputs. Run order in a raw file can vary when jobs use multiple threads. The analysis sorts by seed.

For optional typesetting, install [Pandoc](https://pandoc.org/), [Tectonic](https://tectonic-typesetting.github.io/), and the DejaVu Serif system font. Run `python analysis/build_documents.py`. The generated LaTeX sources can also be compiled from their own folders. The paper expects figure images in the sibling `figures` folder.

## Read the results

- Both scenarios have 256 attempts and 256 resolved outcomes. No run met the computer record limit.
- A G100 birth census counts all births in that pedigree generation by the cutoff, including members who died. The living census includes survivors from all pedigree generations. The two living windows retain survivors in the indicated generations.
- Founder-count distributions include zero outcomes. Ancestor-share and founder-majority probabilities use eligible runs with at least two census members. The analysis includes exact counts and pointwise Wilson intervals.
- A branch maximum at a given pedigree generation is the largest strict-descendant count of any ancestor there. The `ancestry-profile` vectors begin at G0. Each founding-count vector lists founders 1–100, including zeros.
- In the example run, G100 first appears at year 3,851. By year 4,250 there are 1,010 G100 births across two founder lines and 1,497 living males. The original NetLogo diagram samples displayed records. The reported pedigree measures use the full selected census.
- The male age-survival values are embedded in the model. The two derived age-schedule files expose these same values, survival to each age, and the calculated birth kernel. Demographic sources and the implementation assumptions are in the ODD protocol.

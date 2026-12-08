"""Build the PDF and editable Word manuscript from the included Markdown."""

import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "manuscript" / "layout.tex"
COMMON = [
    "--from=markdown+implicit_figures",
    "--standalone",
    "--metadata=lang:en-US",
    "--variable=fontsize:11pt",
    "--variable=geometry:top=0.72in,bottom=0.72in,left=0.78in,right=0.78in",
    "--variable=mainfont:DejaVu Serif",
    "--variable=colorlinks:true",
    "--variable=urlcolor:teal",
    "--include-in-header", str(LAYOUT),
]


def generate(folder, stem, word):
    directory = ROOT / folder
    source = stem + ".md"
    latex = stem + ".tex"
    subprocess.run(["pandoc", source, *COMMON, "-o", latex], cwd=directory, check=True)
    subprocess.run(["tectonic", latex, "--keep-logs", "--outdir", str(directory)],
                   cwd=directory, check=True)
    if word:
        subprocess.run(["pandoc", source, "-o", stem + ".docx"], cwd=directory, check=True)


if __name__ == "__main__":
    for name in ("pandoc", "tectonic"):
        if not shutil.which(name):
            raise SystemExit(f"Install {name} to rebuild the documents.")
    jobs = [("manuscript", "Ancestral_Compression_Paper", True), ("protocol", "ODD_Protocol_V501", False)]
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(lambda item: generate(*item), jobs))

"""Replay the two original BehaviorSpace experiments in NetLogo 6.4.0."""

import argparse
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--launcher", type=Path, required=True,
                        help="Path to NetLogo_Console.exe, NetLogo_Console, or netlogo-headless.sh")
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--output", type=Path, default=ROOT/"reproduction"/"raw")
    args = parser.parse_args()
    launcher = args.launcher.resolve(strict=True)
    if args.threads < 1:
        parser.error("--threads must be at least 1")
    args.output.mkdir(exist_ok=True, parents=True)
    command = [str(launcher)]
    if "console" in launcher.name.lower() or "console" in args.launcher.name.lower():
        command.append("--headless")
    for scenario in ("baseline", "critical"):
        target = args.output.resolve() / f"{scenario}-behaviorspace.csv"
        partial = target.with_suffix(".working.csv")
        subprocess.run([
            *command, "--model", str(ROOT/"model"/"Ancestral_Compression_V501.nlogo"),
            "--setup-file", str(ROOT/"model"/"V501_Experiments.xml"), "--experiment", scenario,
            "--threads", str(args.threads), "--table", str(partial),
        ], check=True)
        os.replace(partial, target)
        print(f"{scenario}: {target}")


if __name__ == "__main__":
    main()

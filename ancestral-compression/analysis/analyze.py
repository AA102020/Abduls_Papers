"""Recalculate V501 paper tables and plots from the included BehaviorSpace data."""

import argparse
import csv
import gzip
import json
import math
import re
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
import numpy as np
from scipy.optimize import brentq
from scipy.stats import poisson

ROOT = Path(__file__).resolve().parents[1]
GROUPS = {
    "g100": "Target birth cohort",
    "living": "All living males",
    "g98_100": "Living G to G-2",
    "g97_100": "Living G to G-3",
}
REGIMES = {"baseline": 1.017966766083255, "critical": 1.0}
HORIZON = 4250
GENERATION = 100
ANCESTOR = 78
COLORS = {"baseline": "#006b7d", "critical": "#a64b24"}
LABELS = {"baseline": "Baseline · m = 1.018", "critical": "Critical · m = 1.000"}
COLS = ("[run number]", "[step]", "run-seed", "mean-sons",
        'table:get simulation "status"', 'table:get simulation "year"',
        'table:get simulation "size"', 'table:get simulation "max-generation"',
        'table:get simulation "first-target-year"')
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9.5, "axes.titlesize": 11,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
    "grid.alpha": .22, "axes.axisbelow": True, "savefig.facecolor": "white",
    "svg.fonttype": "none",
})


def open_csv(path):
    return gzip.open(path, "rt", encoding="utf-8", newline="") if path.suffix == ".gz" \
        else path.open(encoding="utf-8", newline="")


def vector(value):
    if not (value.startswith("[") and value.endswith("]")):
        raise ValueError(f"Invalid NetLogo vector {value}")
    return [int(float(item)) for item in value[1:-1].split()]


def read_runs(path, scenario):
    with open_csv(path) as stream:
        reader = csv.reader(stream)
        header = next(row for row in reader if row and row[0] == "[run number]")
        expected = list(COLS)
        for name in GROUPS.values():
            ids = f'(census-ids simulation run-settings "{name}")'
            expected.extend([f"length {ids}", f"founder-counts-for simulation {ids}",
                             f"item 1 (ancestry-profile simulation {ids})"])
        if header != expected:
            raise ValueError(f"Unexpected metrics in {path}")
        rows = sorted(reader, key=lambda row: int(row[2]))
    assert [int(row[2]) for row in rows] == list(range(20261205, 20261461)), path
    result = []
    for row in rows:
        assert len(row) == len(header) and float(row[3]) == REGIMES[scenario]
        run_number, step, seed = (int(row[j]) for j in (0, 1, 2))
        year, records, deepest, first = map(int, row[5:9])
        status = row[4]
        assert (status == "Final year" and year == HORIZON) or (
            status in {"Extinct", "Record limit"} and year <= HORIZON)
        groups = {}
        for index, name in enumerate(GROUPS):
            start = 9 + 3 * index
            n = int(row[start])
            sizes, maxima = [vector(cell) for cell in row[start + 1:start + 3]]
            assert len(sizes) == 100 and sum(sizes) == n
            assert len(maxima) == deepest + 1 and all(0 <= value <= n for value in maxima)
            assert all(older >= later for older, later in zip(maxima, maxima[1:]))
            groups[name] = {"n": n, "sizes": sizes, "maxima": maxima}
        assert (first >= 0) == (groups["g100"]["n"] > 0)
        assert (groups["g98_100"]["n"] <= groups["g97_100"]["n"] <= groups["living"]["n"])
        if status == "Extinct":
            assert groups["living"]["n"] == 0
        result.append({"scenario": scenario, "run_number": run_number, "seed": seed,
                       "m": float(row[3]), "status": status, "end_year": year,
                       "records": records, "deepest": deepest, "first_g100": first, "groups": groups})
    return result


def represented(group):
    return sum(size > 0 for size in group["sizes"])


def at_generation(group, generation):
    values = group["maxima"]
    return values[generation] if generation < len(values) else 0


def passes(count, n, threshold=None):
    return n > 0 and (2 * count > n if threshold is None else 100 * count >= threshold * n)


def latest(group, threshold=None):
    return next((g for g in range(len(group["maxima"]) - 1, -1, -1)
                 if passes(group["maxima"][g], group["n"], threshold)), -1)


def statistic(values):
    return {"mean": float(np.mean(values)), "mcse": float(np.std(values, ddof=1) / math.sqrt(len(values))),
            "p10": float(np.quantile(values, .1)), "median": float(np.median(values)),
            "p90": float(np.quantile(values, .9)), "n": len(values)}


def proportion(hits, total):
    if not total:
        return {"x": 0, "n": 0, "p": None, "low": None, "high": None}
    p = hits / total
    z = 1.95996398454005
    scale = 1 + z*z / total
    center = (p + z*z / (2*total)) / scale
    width = z * math.sqrt(p*(1-p)/total + z*z/(4*total*total)) / scale
    return {"x": int(hits), "n": total, "p": p,
            "low": max(0.0, center - width), "high": min(1.0, center + width)}


def estimate(population, condition):
    return proportion(sum(condition(item) for item in population), len(population))


def group_statistics(runs, name):
    groups = [run["groups"][name] for run in runs]
    nonempty = [row for row in groups if row["n"] > 0]
    eligible = [row for row in groups if row["n"] >= 2]
    founders = [represented(row) for row in groups]
    return {
        "population": statistic([row["n"] for row in groups]),
        "founders": statistic(founders),
        "founders_nonempty": statistic([represented(row) for row in nonempty]),
        "founder_distribution": {str(k): int(founders.count(k)) for k in range(101)},
        "empty": estimate(groups, lambda row: row["n"] == 0),
        "single": estimate(nonempty, lambda row: represented(row) == 1),
        "exactly_five": proportion(founders.count(5), len(groups)),
        "one_to_five": estimate(nonempty, lambda row: represented(row) <= 5),
        "founder_majority": estimate(eligible, lambda row: 2*max(row["sizes"]) > row["n"]),
        "top_share": statistic([max(row["sizes"]) / row["n"] for row in nonempty]),
        "g78_q64": estimate(eligible, lambda row: passes(at_generation(row, ANCESTOR), row["n"], 64)),
        "g78_majority": estimate(eligible, lambda row: passes(at_generation(row, ANCESTOR), row["n"])),
        "g78_q64_exact": estimate(eligible, lambda row: latest(row, 64) == ANCESTOR),
        "g78_majority_exact": estimate(eligible, lambda row: latest(row) == ANCESTOR),
        "latest64": statistic([latest(row, 64) for row in eligible if latest(row, 64) >= 0]),
        "latest_majority": statistic([latest(row) for row in eligible if latest(row) >= 0]),
    }


def analytical_benchmarks(model_text, mean):
    code = model_text.split("@#$#@#$#@")[0]
    age_values = re.search(r"to-report somalia-survival[\s\S]*?report\s*\[([^]]+)\]", code)[1]
    p = np.asarray([float(value) for value in age_values.split()])
    assert len(p) == 101 and all((p >= 0) & (p <= 1)) and p[-1] == 0
    age = np.arange(len(p))
    survive = np.r_[1, np.cumprod(p[:-1])]
    death = survive * (1-p)
    assert np.isclose(death.sum(), 1)
    weights = np.exp(-0.5 * ((age - 42.514117485143124) / 10)**2)
    weights[(age < 15) | (age > 79)] = 0
    weights /= weights.sum()
    exposure = np.cumsum(weights)
    sons = np.arange(22)
    def probability(scale):
        rate = np.array([.5, 1.5])[:, None] * scale * exposure
        law_by_age = np.concatenate((poisson.pmf(sons[:-1], rate[:, :, None]),
                       poisson.sf(20, rate)[:, :, None]), axis=2).mean(axis=0)
        return law_by_age
    def expected(scale):
        return float(death @ probability(scale) @ sons)
    scale = brentq(lambda scale: expected(scale) - mean, 0, 8)
    law = death @ probability(scale)
    capped_cum_mean = probability(scale) @ sons
    birth_mass = survive * np.diff(np.r_[0, capped_cum_mean])
    assert np.isclose(np.sum(birth_mass), mean) and np.isclose(law @ sons, mean)
    q = 0.0
    for _ in range(GENERATION):
        q = float(np.polynomial.polynomial.polyval(q, law))
    age_births = np.zeros(HORIZON + 1)
    age_births[0] = 100
    for year in range(1, HORIZON + 1):
        width = min(year, len(birth_mass)-1)
        age_births[year] = birth_mass[1:width+1] @ age_births[year-width:year][::-1]
    age_living = np.convolve(age_births, survive)[:HORIZON+1]
    births = np.array([100.])
    for _ in range(GENERATION):
        births = np.convolve(births, birth_mass)[:HORIZON+1]
    info = {"mean_sons": mean, "p_zero_sons": float(law[0]),
            "offspring_variance": float(law @ (sons-mean)**2), "fertility_scale": scale,
            "expected_paternal_age": float(age @ birth_mass / mean),
            "expected_living_y4250": float(age_living[-1]), "expected_g100_y4250": float(births.sum()),
            "expected_g100_full": float(100 * mean**GENERATION),
            "expected_founders_full": float(100*(1-q)), "p_any_founder_full": float(1-q**100)}
    return info, p, survive, birth_mass, law, age_living


def write_csv(path, headings, rows):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(headings)
        writer.writerows(rows)


def save_figure(figure, name, figures):
    figure.savefig(figures/f"{name}.svg", bbox_inches="tight", pad_inches=.09)
    figure.savefig(figures/f"{name}.png", dpi=250, bbox_inches="tight", pad_inches=.09)
    plt.close(figure)


def figures_and_curves(study, results, output, figures):
    max_f = max(max(int(k) for k, n in m["groups"]["g100"]["founder_distribution"].items() if n)
                for m in results.values())
    fig, axes = plt.subplots(1, 2, figsize=(8.7, 3.1), layout="constrained")
    x = np.arange(max_f+1)
    for index, (scenario, metrics) in enumerate(results.items()):
        fdist = metrics["groups"]["g100"]["founder_distribution"]
        n = metrics["resolved"]
        axes[0].bar(x + (-.19 if index == 0 else .19),
                    [fdist[str(g)]/n for g in x], width=.36, color=COLORS[scenario], label=LABELS[scenario])
        living = sorted(run["groups"]["living"]["n"] for run in study[scenario] if run["status"] != "Record limit")
        axes[1].step(living, (np.arange(len(living))+1)/len(living),
                     color=COLORS[scenario], where="post", label=LABELS[scenario], linewidth=1.7)
    axes[0].set(xticks=x, xlabel="Founders represented in G100", ylabel="Fraction of resolved runs",
                title="A  |  Founder representation by year 4,250")
    axes[0].yaxis.set_major_formatter(PercentFormatter(1))
    axes[0].legend(frameon=False, fontsize=8.0)
    axes[1].set(xscale="symlog", xlabel="Males alive at year 4,250", ylabel="Cumulative fraction of runs",
                title="B  |  Living population size", ylim=(0, 1.025))
    axes[1].yaxis.set_major_formatter(PercentFormatter(1))
    save_figure(fig, "figure_1_founder_representation", figures)

    fig, axes = plt.subplots(1, 2, figsize=(8.7, 3.15), layout="constrained", sharey=True)
    rows = []
    for axis, name in zip(axes, ("g100", "living")):
        for scenario, runs in study.items():
            selected = [r["groups"][name] for r in runs if r["status"] != "Record limit" and r["groups"][name]["n"] >= 2]
            dots = [estimate(selected, lambda row: passes(at_generation(row, ANCESTOR), row["n"], q))
                    for q in range(1, 101)]
            axis.step(range(1, 101), [dot["p"] for dot in dots], where="post",
                      label=LABELS[scenario], color=COLORS[scenario], linewidth=1.8)
            axis.fill_between(range(1, 101), [dot["low"] for dot in dots], [dot["high"] for dot in dots],
                              step="post", color=COLORS[scenario], alpha=.13, lw=0)
            rows.extend((scenario, name, ANCESTOR, q, dot["x"], dot["n"], dot["p"], dot["low"], dot["high"])
                        for q, dot in enumerate(dots, 1))
        axis.axvline(64, color="#36454f", linewidth=.8, linestyle="--")
        axis.set(xlabel="Required descendant share (%)", xlim=(1, 100), ylim=(0, 1.015))
    axes[0].set(ylabel="Probability of meeting cutoff", title="A  |  G100 birth cohort")
    axes[1].set_title("B  |  All males alive at year 4,250")
    axes[0].yaxis.set_major_formatter(PercentFormatter(1))
    axes[0].legend(frameon=False, fontsize=8.0)
    save_figure(fig, "figure_2_g78_share_probability", figures)
    write_csv(output/"share_probability_g78.csv",
              ["scenario","census","ancestor_generation","threshold_percent","hits","eligible","p","low_95","high_95"], rows)


def summarize(study, model, output, figures):
    stats = {}
    benchmark_rows = []
    for name, runs in study.items():
        selected = [row for row in runs if row["status"] != "Record limit"]
        bench, p, survive, rates, law, living = analytical_benchmarks(model, REGIMES[name])
        stats[name] = {
            "attempted": len(runs), "resolved": len(selected),
            "capacity_limited": len(runs)-len(selected),
            "census_extinct": estimate(selected, lambda run: run["status"] == "Extinct"),
            "reached_g100": estimate(selected, lambda run: run["first_g100"] >= 0),
            "first_g100": statistic([row["first_g100"] for row in selected if row["first_g100"] >= 0]),
            "records": statistic([row["records"] for row in selected]),
            "benchmark": bench,
            "groups": {name: group_statistics(selected, name) for name in GROUPS},
        }
        matched = [row for row in selected if all(row["groups"][name]["n"] >= 2 for name in ("g100", "living"))]
        stats[name]["matched_censuses"] = {
            "n": len(matched),
            "g100_g78_q64": estimate(matched, lambda row: passes(at_generation(row["groups"]["g100"],78),row["groups"]["g100"]["n"],64)),
            "living_g78_q64": estimate(matched, lambda row: passes(at_generation(row["groups"]["living"],78),row["groups"]["living"]["n"],64)),
        }
        benchmark_rows.append((name, *bench.values()))
        write_csv(output/f"lifetime_offspring_law_{name}.csv", ["sons","probability"], enumerate(law))
        write_csv(output/f"birth_schedule_{name}.csv", ["age","p_survive_next_year","p_survive_to_age","expected_sons_at_age_per_newborn"],
                  zip(range(len(p)), p, survive, rates))
    write_csv(output/"analytic_benchmarks.csv", ["scenario", *stats["baseline"]["benchmark"]], benchmark_rows)
    (output/"summary.json").write_text(json.dumps(stats, indent=2)+"\n", encoding="utf-8")

    headings = ["scenario", "run_number", "seed", "mean_sons", "status", "end_year", "records",
                "deepest_generation", "first_g100", "census", "size", "founders", "largest_founder_count",
                "largest_g78_branch", "latest_64_generation", "latest_strict_majority_generation"]
    values = []
    for runs in study.values():
        for run in runs:
            for name, group in run["groups"].items():
                resolved = run["status"] != "Record limit"
                values.append((run["scenario"], run["run_number"], run["seed"], run["m"], run["status"],
                               run["end_year"], run["records"], run["deepest"], run["first_g100"], name, group["n"],
                               represented(group), max(group["sizes"]), at_generation(group, ANCESTOR),
                               latest(group,64) if resolved and group["n"] >= 2 else "",
                               latest(group) if resolved and group["n"] >= 2 else ""))
    write_csv(output/"run_census_summary.csv", headings, values)
    figures_and_curves(study, stats, output, figures)
    return stats


def example_figure(example, figures, model):
    prefix = example / "seed_20261205"
    with Path(f"{prefix}-annual.csv").open() as stream:
        annual = list(csv.DictReader(stream))
    with Path(f"{prefix}-ancestors.csv").open() as stream:
        ancestry = list(csv.DictReader(stream))
    years = [int(row["year"]) for row in annual]
    living = [int(row["living_males"]) for row in annual]
    n = int(annual[-1]["target_birth_cohort"])
    maxima = [0] * GENERATION
    for row in ancestry:
        generation = int(row["generation"])
        if generation < GENERATION:
            maxima[generation] = max(maxima[generation], int(row["strict_descendants"]))
    _, _, _, _, _, expectation = analytical_benchmarks(model, REGIMES["baseline"])
    fig, axes = plt.subplots(1, 2, figsize=(8.7, 3.08), layout="constrained")
    axes[0].plot(years, living, color=COLORS["baseline"], lw=1.05, label="NetLogo seed 20261205")
    axes[0].plot(years, expectation, linestyle="--", color="#2c3e50", lw=1.3, label="Expected living census")
    axes[0].set(xlabel="Calendar year of simulation", ylabel="Males alive", title="A  |  Same rules, one random trajectory")
    axes[0].legend(frameon=False, fontsize=8.1)
    axes[1].step(range(GENERATION), np.array(maxima)/n, where="post", color=COLORS["baseline"], lw=1.6)
    axes[1].axhline(.5, color="#2c3e50", linestyle="--", linewidth=.85)
    axes[1].axvline(78, color="#6d7780", linestyle=":", linewidth=.9)
    axes[1].set(xlabel="Ancestor generation", ylabel="Largest branch share", title="B  |  G100 births in this run", ylim=(0, 1))
    axes[1].yaxis.set_major_formatter(PercentFormatter(1))
    save_figure(fig, "figure_3_seeded_run", figures)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=ROOT/"data"/"raw")
    parser.add_argument("--output", type=Path, default=ROOT/"data"/"derived")
    parser.add_argument("--figures", type=Path, default=ROOT/"figures")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    args.figures.mkdir(parents=True, exist_ok=True)
    study = {}
    for scenario in REGIMES:
        path = args.raw/f"{scenario}-behaviorspace.csv"
        study[scenario] = read_runs(path if path.exists() else path.with_suffix(".csv.gz"), scenario)
    model = (ROOT/"model"/"Ancestral_Compression_V501.nlogo").read_text(encoding="utf-8")
    stats = summarize(study, model, args.output, args.figures)
    example_figure(ROOT/"data"/"example", args.figures, model)
    for scenario, metrics in stats.items():
        print(f"{scenario}  {metrics['resolved']}/{metrics['attempted']} resolved  "
              f"G100 reached in {metrics['reached_g100']['x']} runs")


if __name__ == "__main__":
    main()

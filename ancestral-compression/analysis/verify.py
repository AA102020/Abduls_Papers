"""Verify the frozen model, benchmark output, and illustrative pedigree."""
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

from analyze import ROOT, read_runs


def read(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def main():
    sha = hashlib.sha256((ROOT/"model"/"Ancestral_Compression_V501.nlogo").read_bytes()).hexdigest()
    assert sha == "99716a75771d8f7155ca5dec90396d5adde83a6c811fa8a48a09572f11ffe98d"
    runs = {}
    for scenario in ("baseline", "critical"):
        runs[scenario] = read_runs(ROOT/"data"/"raw"/f"{scenario}-behaviorspace.csv.gz", scenario)
    path = ROOT/"data"/"example"/"seed_20261205"
    persons = read(Path(f"{path}-pedigree.csv"))
    assert len(persons) == 55391
    pater = [int(row["father_id"]) for row in persons]
    founder = [int(row["founder"]) for row in persons]
    birth = [int(row["birth_year"]) for row in persons]
    death = [int(row["death_year"]) for row in persons]
    generation = [int(row["generation"]) for row in persons]
    children = Counter(pater)
    for i, (row, p) in enumerate(zip(persons, pater)):
        assert i == int(row["male_id"])
        assert 0 <= int(row["sons"]) <= 21 and int(row["sons"]) == children[i]
        assert row["fertility_multiplier"] in ("0.5", "1.5")
        if i < 100:
            assert p == -1 and founder[i] == i + 1 and generation[i] == birth[i] == 0
        else:
            assert 0 <= p < i and generation[i] == generation[p]+1 and founder[i] == founder[p]
            assert 15 <= birth[i]-birth[p] <= 79 and (death[p] == -1 or birth[i] < death[p])
        assert death[i] == -1 or 1 <= death[i]-birth[i] <= 101
    by_birth = Counter(birth[100:])
    by_death = Counter(value for value in death if value >= 0)
    living = 100
    for row in read(Path(f"{path}-annual.csv")):
        y = int(row["year"])
        assert int(row["births"]) == by_birth[y] and int(row["deaths"]) == by_death[y]
        living += by_birth[y]-by_death[y]
        assert int(row["living_males"]) == living
    g100 = [i for i, g in enumerate(generation) if g == 100]
    counts = Counter()
    for i in g100:
        p = pater[i]
        while p >= 0:
            counts[p] += 1
            p = pater[p]
    maximum = [0]*111
    for i, count in counts.items():
        maximum[generation[i]] = max(maximum[generation[i]], count)
    seed = runs["baseline"][0]
    assert seed["seed"] == 20261205 and seed["first_g100"] == 3851
    assert len(g100) == seed["groups"]["g100"]["n"] == 1010
    assert living == seed["groups"]["living"]["n"] == 1497
    assert maximum == seed["groups"]["g100"]["maxima"]
    assert maximum[78] == 93 and counts[3901] == 656 and counts[44202] == 13
    for row in read(Path(f"{path}-ancestors.csv")):
        i = int(row["ancestor_id"])
        assert int(row["strict_descendants"]) == counts[i]
    split = [int(row["descendants"]) for row in read(Path(f"{path}-partition.csv"))]
    assert split == [93,244,601,72] and sum(split) == 1010
    derived = json.loads((ROOT/"data"/"derived"/"summary.json").read_text())
    bench = read(Path(f"{path}-benchmark.csv"))
    assert abs(float(bench[0]["expected_living"]) - derived["baseline"]["benchmark"]["expected_living_y4250"]) < 1e-7
    assert abs(float(bench[1]["expected_births"]) - derived["baseline"]["benchmark"]["expected_g100_y4250"]) < 1e-7
    assert derived["baseline"]["groups"]["g100"]["g78_q64"]["x"] == 15
    assert derived["critical"]["groups"]["g100"]["g78_q64"]["x"] == 50
    print("Verified the V501 model hash, 512 runs, 55,391 example records, and analytical benchmarks.")


if __name__ == "__main__":
    main()

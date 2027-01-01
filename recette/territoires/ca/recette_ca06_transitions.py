"""CA06.3: documentary overlaps, never institutional successions."""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

SOURCE = Path(__file__).parent / "corpus-v0.3/ressorts.json"
ALIASES = {"Loire-Inférieure": "Loire-Atlantique"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def partition(rows, source, series):
    result = {}
    counts = Counter()
    for row in rows:
        if row["source_id"] != source or row["serie"] != series:
            continue
        tokens = [d.strip() for d in row["composition_source"].split(",")]
        departments = [ALIASES.get(d, d) for d in tokens]
        require(all(departments), "Empty department")
        require(row["id"] not in result, "Duplicate observation ID")
        require(len(departments) == len(set(departments)), "Duplicate in observation")
        result[row["id"]] = (row["label"], set(departments))
        counts.update(departments)
    require(len(counts) == 90 and all(v == 1 for v in counts.values()),
            f"Invalid partition: {source}/{series}")
    return result, set(counts)


def calculate(raw):
    rows = json.loads(raw)
    require(len(rows) == 197, "Unexpected corpus size")
    require(len({r["id"] for r in rows}) == len(rows), "Duplicate corpus ID")
    regions, universe = partition(rows, "CA-S40", None)
    report = {"schema": "adlfi.recette.ca06.transitions.v1",
              "status": "CANDIDAT_NON_PUBLIABLE",
              "source_sha256": hashlib.sha256(raw).hexdigest(),
              "aliases": ALIASES, "series": {},
              "limits": ["Internal comparison of documentary compositions only",
                         "No independent historical departmental inventory",
                         "No institutional succession or geometry inferred"]}
    for series, expected in (("P", (17, 21, 32, 4, 21)), ("H", (18, 22, 33, 5, 20))):
        old, u1 = partition(rows, "CA-S08", series)
        new, u2 = partition(rows, "CA-S15", series)
        require(u1 == u2 == universe, "Department sets differ")
        edges = []
        for a, (al, x) in sorted(old.items()):
            for b, (bl, y) in sorted(new.items()):
                z = x & y
                if not z:
                    continue
                relation = ("identique" if x == y else "inclusion_origine" if x <= y
                            else "inclusion_destination" if y <= x else "recouvrement_partiel")
                edges.append({"from": a, "to": b, "from_label": al, "to_label": bl,
                              "departements": sorted(z), "relation": relation})
        require(Counter(d for e in edges for d in e["departements"]) == Counter(universe),
                "Edges fail to partition departments")
        exact = [e for e in edges if e["relation"] == "identique"]
        splits = sorted(k for k in old if sum(e["from"] == k for e in edges) > 1)
        merges = sorted(k for k in new if sum(e["to"] == k for e in edges) > 1)
        regional = []
        for rid, (label, members) in sorted(regions.items()):
            children = sorted(k for k, (_, d) in new.items() if d <= members)
            require(children and set.union(*(new[k][1] for k in children)) == members,
                    f"Region not reconstructed: {rid}")
            regional.append({"region": rid, "label": label, "units": children})
        exact_regions = sum(len(r["units"]) == 1 for r in regional)
        require((len(old), len(new), len(edges), len(exact), exact_regions) == expected,
                f"Non-regression failure: {series}")
        require(len(splits) == 10 and len(merges) == 9, "Unexpected recompositions")
        report["series"][series] = {"edges": edges, "splits": splits, "recompositions": merges,
                                    "regions_1960": regional, "departments": sorted(universe),
                                    "counts": {"old": len(old), "new": len(new), "edges": len(edges),
                                               "identical": len(exact), "exact_regions": exact_regions}}
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=SOURCE)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = calculate(args.source.read_bytes())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                           encoding="utf-8")
    print("CA06.3 OK: 90 departments, 65 overlaps, 21 regional partitions per series")


if __name__ == "__main__":
    main()

"""Recompute aggregate release statistics from matching message and provenance files."""

import argparse
import json
from pathlib import Path
from collections import Counter
from contract import parse, require
from dataset import paired_rows, validate_files, read

TASKS = ("whole", "plan", "resume", "discover", "repair")
ROOTS = ("Physlib", "PhyslibAlpha", "QuantumInfo")
CUTS = (32, 64, 128, 256, 512, 1024)


def summarize(path):
    manifest = read(path / "manifest.json")
    validate_files(path, manifest)
    parents = {}
    seen = set()
    for row, r in paired_rows(path):
        require(row["id"] == r["id"] and r["id"] not in seen, "row identity")
        seen.add(r["id"])
        t = r["task"]
        root = r["module"].split(".")[0]
        require(root in ROOTS and t in TASKS, "scope")
        p = parents.setdefault(r["parent"], dict(root=root, tasks=set()))
        require(p["root"] == root and t not in p["tasks"], "duplicate view")
        p["tasks"].add(t)
        if t == "whole":
            k, q, a = parse(row, True)
            require(k == t, "whole")
            p["bytes"] = len(a.encode("utf-8"))

    def group(ps):
        sizes = sorted(p["bytes"] for p in ps)
        counts = Counter(t for p in ps for t in p["tasks"])
        freq = Counter(len(p["tasks"]) for p in ps)
        return dict(
            rows=sum(counts.values()),
            parents=len(ps),
            tasks={t: counts[t] for t in TASKS},
            coverage={str(j): freq[j] for j in range(1, 6)},
            complete=freq[5],
            median=sizes[(len(sizes) - 1) // 2] if sizes else None,
            p90=sizes[(len(sizes) * 9 - 1) // 10] if sizes else None,
        )

    all_ps = list(parents.values())
    total = group(all_ps)
    c = manifest["counts"]
    require(
        all(c[n] == total[n] for n in ["parents", "rows", "complete", "tasks"]),
        "count drift",
    )
    roots = {r: group([p for p in all_ps if p["root"] == r]) for r in ROOTS}
    require({k: v["rows"] for k, v in roots.items()} == c["scope"], "scope drift")
    by_length = [
        group(
            [p for p in all_ps if p["bytes"] > lo and (hi is None or p["bytes"] <= hi)]
        )
        for lo, hi in zip((0, *CUTS), (*CUTS, None))
    ]
    require(sum(a["parents"] for a in by_length) == total["parents"], "bucket mismatch")
    return dict(
        files=manifest["files"],
        total=total,
        roots=roots,
        byte_upper_bounds=[*CUTS, None],
        by_length=by_length,
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("snapshot", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    args.output.write_text(json.dumps(summarize(args.snapshot), indent=2) + "\n")

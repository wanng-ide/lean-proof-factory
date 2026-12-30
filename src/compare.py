"""Match candidate rows to a fresh local Lean run on the same pinned source module."""

import argparse
from pathlib import Path
from dataset import rows, require, read, digest, pairs, PROFILE


def compare(snapshot, run, module):
    meta = read(snapshot / "manifest.json")
    require(meta["upstream"] == PROFILE, "profile")
    paths = [
        idx
        for name, _, idx in pairs(meta)
        if name is None or name == module.split(".")[0]
    ]
    require(
        len(paths) == 1 and digest(snapshot / paths[0]) == meta["files"][paths[0]],
        "snapshot index",
    )
    local = run / "data"
    require(
        read(local / "graph.json")["revision"] == PROFILE["revision"], "wrong upstream"
    )
    require(read(local / "readback.json")["flags"] == 0, "run audit")
    ok = {
        h for v in rows(local / "jobs.jsonl") if v["module"] == module for h in v["ok"]
    }
    fresh = {
        r["id"]: r
        for r in rows(local / "index.jsonl")
        if r["module"] == module and r["receipt"] in ok and not r["flags"]
    }
    selected = {r["id"]: r for r in rows(snapshot / paths[0]) if r["module"] == module}
    require(selected, "no published entries for module")
    shared = selected.keys() & fresh.keys()
    for k in shared:
        for field in (
            "parent",
            "task",
            "module",
            "target",
            "source",
            "type",
            "proof",
            "program",
            "shape",
        ):
            require(selected[k][field] == fresh[k][field], k + " mismatch " + field)
    print(
        f"{module}: matched={len(shared)}, candidate={len(selected)}, local={len(fresh)}"
    )
    require(
        set(selected) <= set(fresh),
        "local run did not reproduce every candidate ID in this module",
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("snapshot", type=Path)
    p.add_argument("run", type=Path)
    p.add_argument("module")
    a = p.parse_args()
    compare(a.snapshot, a.run, a.module)

"""Apply an explicit file review list to a local export. This does not confer a license."""

from dataset import (
    DATA,
    INDEX,
    HERE,
    PROFILE,
    read,
    rows,
    digest,
    require,
    parse,
    sha,
    canonical,
)
from collections import defaultdict, Counter
from pathlib import Path
from itertools import zip_longest
import argparse, tempfile, json


def curate(source, target):
    require(not target.exists(), "target must be new")
    prev = read(source / "manifest.json")
    require(
        prev["upstream"] == PROFILE
        and prev["files"] == {p: digest(source / p) for p in [DATA, INDEX]},
        "not a verified input pair",
    )
    rules = read(HERE / "inputs/public-hold.json")
    blocked = {p[:-5].replace("/", ".") for p in rules}
    files = set()
    parents = defaultdict(set)
    fields = defaultdict(set)
    reasons = Counter()
    tasks = Counter()
    scope = Counter()
    methods = Counter()
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        out = Path(tmp) / "candidate"
        (out / "provenance").mkdir(parents=True)
        with (
            (source / DATA).open("rb") as a,
            (source / INDEX).open("rb") as b,
            (out / DATA).open("wb") as train,
            (out / INDEX).open("wb") as idx,
        ):
            for u, v in zip_longest(a, b):
                require(u and v, "truncated")
                i = json.loads(v)
                row = json.loads(u)
                require(i["id"] == row["id"], "misalignment")
                p = i["path"]
                if p in rules:
                    require(i["source"] == rules[p]["sha256"], "hold source changed")
                    reasons[rules[p]["reason"]] += 1
                    continue
                if i["task"] == "plan" and any(
                    c["module"] in blocked for c in parse(row, True)[1]["candidates"]
                ):
                    reasons["signature-from-held-file"] += 1
                    continue
                parents[i["parent"]].add(i["task"])
                files.add(p)
                for field in ("type", "program", "proof", "shape"):
                    fields[field].add(i[field])
                tasks[i["task"]] += 1
                methods[i["method"]] += 1
                scope[i["module"].split(".")[0]] += 1
                train.write(u)
                idx.write(v)
        require(parents and all("whole" in ts for ts in parents.values()), "no whole")
        counts = dict(
            rows=sum(tasks.values()),
            parents=len(parents),
            complete=sum(len(ts) == 5 for ts in parents.values()),
            modules=len(files),
            **{k + "s": len(v) for k, v in fields.items()},
            tasks=dict(tasks),
            scope=dict(scope),
            methods=dict(methods),
        )
        require(
            counts["rows"] + sum(reasons.values()) == prev["counts"]["rows"],
            "size mismatch",
        )
        meta = dict(
            prev,
            counts=counts,
            files={p: digest(out / p) for p in [DATA, INDEX]},
            review=dict(
                input_rows=prev["counts"]["rows"],
                held_rows=dict(reasons),
                rules_sha256=sha(canonical(rules)),
            ),
        )
        (out / "manifest.json").write_text(
            json.dumps(meta, indent=2, sort_keys=True) + "\n"
        )
        out.rename(target)
        print(canonical(meta))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("destination", type=Path)
    a = p.parse_args()
    curate(a.source, a.destination)

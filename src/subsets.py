"""Separate a curated, source-sorted snapshot into disjoint source subsets without reserialization."""

import argparse
from collections import Counter, defaultdict
from contextlib import ExitStack
from pathlib import Path
from itertools import zip_longest
import json, tempfile, hashlib
from dataset import DATA, INDEX, PROFILE, digest, read, require, validate_files


def split(source, dest):
    meta = read(source / "manifest.json")
    require(not dest.exists(), "output must not exist")
    require(
        meta["upstream"] == PROFILE and "subsets" not in meta,
        "need flat Physlib snapshot",
    )
    require(
        meta["files"] == {f: digest(source / f) for f in (DATA, INDEX)},
        "input checksum",
    )
    names = PROFILE["roots"]
    require(set(meta["counts"]["scope"]) == set(names), "need all three source roots")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        out = Path(tmp) / "release"
        parts = {}
        parents = {}
        seen = set()
        tasks = defaultdict(Counter)
        coverage = defaultdict(set)
        with ExitStack() as stk:
            targets = {}
            for name in names:
                train = f"data/{name}/{DATA}"
                index = f"provenance/{name}/index.jsonl"
                parts[name] = {"train": train, "index": index}
                for p in (train, index):
                    (out / p).parent.mkdir(parents=True, exist_ok=True)
                    targets[p] = stk.enter_context((out / p).open("wb"))
            with (source / DATA).open("rb") as a, (source / INDEX).open("rb") as b:
                for line, proof in zip_longest(a, b):
                    require(line and proof, "input lengths")
                    item = json.loads(proof)
                    p = item["parent"]
                    name = item["module"].split(".")[0]
                    require(
                        name in parts and parents.setdefault(p, name) == name,
                        "parent spans subsets",
                    )
                    require(
                        json.loads(line)["id"] == item["id"] and item["id"] not in seen,
                        "ID overlap or mismatch",
                    )
                    require(
                        item["task"] not in coverage[p], "duplicate task per parent"
                    )
                    coverage[p].add(item["task"])
                    tasks[name][item["task"]] += 1
                    seen.add(item["id"])
                    targets[parts[name]["train"]].write(line)
                    targets[parts[name]["index"]].write(proof)
        hashes = {f: digest(out / f) for spec in parts.values() for f in spec.values()}
        for name, part in parts.items():
            members = [p for p, r in parents.items() if r == name]
            part.update(
                rows=sum(tasks[name].values()),
                parents=len(members),
                complete=sum(len(coverage[p]) == 5 for p in members),
                tasks=dict(tasks[name]),
            )
            require(part["rows"] == meta["counts"]["scope"][name], "subset size")
        release = dict(
            meta, subsets=parts, files=hashes, concatenated_sha256=meta["files"]
        )
        validate_files(out, release)
        (out / "manifest.json").write_text(
            json.dumps(release, indent=2, sort_keys=True) + "\n"
        )
        out.rename(dest)
        print(json.dumps(parts, indent=2))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("snapshot", type=Path)
    cli.add_argument("destination", type=Path)
    a = cli.parse_args()
    split(a.snapshot, a.destination)

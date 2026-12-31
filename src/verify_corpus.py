"""Verify the v0.2.0 corpus offline with the Python standard library. Does not run Lean."""
import argparse
import gzip
import hashlib
import json
import itertools
from collections import Counter, defaultdict
from pathlib import Path

from contract import assemble, canonical, parse, require, sha


def read(path):
    return json.loads(path.read_bytes())


def file_hash(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def hint_match(line, rid, candidate, sid):
    expected = [rid, candidate["key"], sha(candidate["signature"]), sid]
    require(line.rstrip("\n").split("\t") == expected, "hint mismatch at " + rid)


def check(root):
    m = read(root / "manifest.json")
    require(m["version"] == "v0.2.0", "Expected v0.2.0")
    sources = root / "licenses"
    packages = read(sources / "repositories.json")
    credits = (sources / "SignatureSources.txt").read_text(encoding="utf8")
    notices = {line[1:-1] for line in credits.splitlines() if line.startswith("[N") and line.endswith("]")}
    lookup, direct, expected = {}, {}, Counter()
    with gzip.open(sources / "modules.jsonl.gz") as files:
        for line in files:
            spec = json.loads(line)
            sid = spec["source_id"]
            ref = packages[spec["source"]]
            require(spec["licenses"] and set(spec["credits"]) <= notices, sid)
            for name in spec["licenses"]:
                require(Path(name).name == name and (sources / name).is_file(), sid)
            for k in spec["profiles"]:
                key = (k, spec["path"])
                require(key not in direct, sid)
                direct[key] = (ref["revision"], spec["sha256"])
            for k, count in spec["hints"].items():
                key = (k, spec["module"])
                require(key not in lookup, sid)
                lookup[key] = sid
                expected[sid] += count
    data = sorted((root / "data").glob("*/*.messages.jsonl.gz"))
    indexes = sorted((root / "provenance").glob("*/*.index.jsonl.gz"))
    paths = {path.relative_to(root).as_posix() for path in data + indexes}
    require(paths == set(m["files"]), "shards")
    for path in data + indexes:
        rel = path.relative_to(root).as_posix()
        require(file_hash(path) == m["files"][rel], rel)
    seen, parents, tasks, actual, lengths = set(), {}, defaultdict(Counter), Counter(), Counter()
    with gzip.open(sources / "hints.tsv.gz", "rt", encoding="utf8") as hints:
        require(next(hints).strip() == "id\tkey\tsignature_sha256\tsource_id", "hint header")
        for path in data:
            subset = path.parent.name
            index = root / "provenance" / subset / path.name.replace(".messages.", ".index.")
            with gzip.open(path) as samples, gzip.open(index) as provenance:
                for line, paired in itertools.zip_longest(samples, provenance):
                    require(line and paired, str(path))
                    obj, rec = json.loads(line), json.loads(paired)
                    t, q, answer = parse(obj, local=True)
                    rid, profile = obj["id"], rec["profile"]
                    require(rid not in seen and (t, rid) == (rec["task"], rec["id"]), rid)
                    seen.add(rid)
                    require(rec["prompt"] == sha(canonical(obj["messages"][:2])), rid)
                    require(rec["program"] == sha(assemble(t, q, answer)), rid)
                    require(set(rec["axioms"]) <= {"Classical.choice", "Quot.sound", "propext"}, rid)
                    require(rec["revision"] == m["revisions"][profile]["revision"], rid)
                    require(direct[profile, rec["path"]] == (rec["revision"], rec["source"]), rid)
                    which, jobs = parents.setdefault(rec["parent"], (subset, set()))
                    require(which == subset and t not in jobs, rid)
                    jobs.add(t)
                    tasks[subset][t] += 1
                    lengths[(len(line) - 1).bit_length()] += 1
                    for c in q.get("candidates", []):
                        sid = lookup[profile, c["module"]]
                        hint_match(next(hints), rid, c, sid)
                        actual[sid] += 1
            print(path.name, len(seen), flush=True)
        require(not hints.readline() and actual == expected, "hint totals")
    hist = Counter()
    for subset, jobs in parents.values():
        require("whole" in jobs, subset)
        hist[subset, len(jobs)] += 1
    for subset, spec in m["by_subset"].items():
        require(tasks[subset] == spec["tasks"], subset)
        require(hist[subset, 5] == spec["complete"], subset)
        require(spec["parents"] == tasks[subset]["whole"], subset)
        require(spec["samples"] == sum(tasks[subset].values()), subset)
    require(set(tasks) == set(m["by_subset"]), "subsets")
    require(len(seen) == m["samples"] and len(parents) == m["parents"], "totals")
    require(dict(sum(tasks.values(), Counter())) == m["tasks"], "task totals")
    require(Counter(str(len(j)) for _, j in parents.values()) == m["coverage"], "coverage")
    require(m["complete"] == m["coverage"]["5"], "all five")
    print(json.dumps(dict(samples=len(seen), theorems=len(parents), hints=sum(actual.values()),
                          sample_bytes_upper_power_of_two=lengths), sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    check(parser.parse_args().snapshot)

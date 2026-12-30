"""Offline audit, not a Lean invocation. Check decoded SFT rows against all source and replay receipts."""

import sys, re, json, hashlib, os, zipfile
from pathlib import Path
from collections import Counter, defaultdict
from itertools import zip_longest
from contract import parse, assemble, make, require, canonical, sha
from policy import Firewall
from lexer import cleanstmt
from functools import lru_cache


def digest(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for z in iter(lambda: f.read(1048576), b""):
            h.update(z)
    return h.hexdigest()


def rd(p):
    return json.loads(p.read_bytes())


def lines(p):
    with p.open("rb") as f:
        for l in f:
            yield json.loads(l)


class Machine:
    def __init__(self, root):
        self.dir = root / "data"
        d = self.dir
        self.meta = rd(d / "graph.json")
        self.parents = {v["id"]: v for v in lines(d / "parents.jsonl")}
        self.ctx = {}
        self.rules = rd(d / "exclusions.json")
        self.gate = Firewall(self.rules, self.parents, self.ctx)
        self.template = rd(d / "templates.json")
        self.receipts = {
            k: r["module"] for r in lines(d / "jobs.jsonl") for k in r["ok"]
        }
        self.version = "Lean 4.37.1; Mathlib " + self.meta["packages"]["mathlib"] + "."
        self.baseline = {k: set(v) for k, v in rd(d / "baseline.json").items()}
        self.root = root
        self.prior = None
        self.seen = set()
        self.types = set()
        self.labels = defaultdict(set)
        self.programs = set()
        self.new = set()
        self.count = Counter()
        self.inc = Counter()
        self.files = 0
        self.pairs = set()
        self.neg = 0

    def validate(self, row, i):
        p = i["parent"]
        m = self.parents[p]
        key = i["key"]
        md = m["module"]
        require(i["id"] == row["id"] and i["id"] not in self.seen, key)
        require(
            i["module"] == md
            and i["target"] == m["target"]
            and i["type"] == m["alpha_type"]
            and i["source"] == m["sha"]
            and m["rev"] == self.meta["revision"],
            key,
        )
        require(
            i["receipt"] in self.receipts and self.receipts[i["receipt"]] == md,
            "receipt " + key,
        )
        require(
            not i["flags"]
            and not m["flags"]
            and set(i["axioms"]) <= {"propext", "Classical.choice", "Quot.sound"},
            key,
        )
        if self.prior != md:
            self.ctx.clear()
            self.gate.in_holdout.cache_clear()
            raw = (self.dir / "sources" / m["path"]).read_bytes()
            require(sha(raw) == m["sha"] == self.meta["nodes"][md]["source"], md)
            self.ctx[m["sha"]] = raw
            self.prior = md
            self.files += 1
        raw = self.ctx[m["sha"]]
        t, q, a = parse(row, True)
        code = assemble(t, q, a)
        require(
            i["program"] == sha(code) and i["task"] == t and t not in self.labels[p],
            key,
        )
        require(not any(u in code for u in ("/Users/", "/private/tmp/")), key)
        v = dict(
            key=key,
            task=t,
            parent=p,
            input={k: r for k, r in q.items() if k not in ("task", "id")},
            answer=a,
        )
        require(make(v, self.template, self.version) == row, "reformat " + key)
        require(
            sha(canonical([m["repo"], m["rev"], m["path"], m["target"]])) == p,
            "parent " + p,
        )
        g = self.gate.gate(v)
        require(
            g["statement"] == m["header"]
            and not g["flags"]
            and not self.gate.dependency(i["deps"])
            and g["program"] == i["program"],
            "screen " + key,
        )
        require(code.encode().startswith(raw[: m["assign_byte"]]), key)
        if t != "discover":
            require(
                code.encode() == raw[: m["end_byte"]] and m["proof_term"] == i["proof"],
                key,
            )
        if t == "whole":
            require(i["type"] not in self.types and not self.labels[p], key)
            self.types.add(i["type"])
        else:
            require("whole" in self.labels[p], key)
        if t == "repair":
            e = i["negative"]
            self.neg += 1
            require(
                e["program"] == sha(q["context"] + q["broken_proof"])
                and e["reproduced"]
                and len(q["diagnostic"]) == 1
                and e["first"] == sha(q["diagnostic"][0]),
                key,
            )
        if t == "discover":
            b = i["bridge"]
            require(
                b["checked"]
                and b["used"]
                and b["offset"] == len((q["context"] + q["proof_prefix"]).encode())
                and len(q["goals"]) == 1
                and b["goal"] == sha(q["goals"][0])
                and "p2_bridge" in a["continuation"],
                key,
            )
        if t == "resume":
            require(i["state"] == sha(canonical(q["goals"])), key)
        if t == "plan":
            require(i["signatures"] == sha(canonical(q["candidates"])), key)
            for e in q["candidates"]:
                n = e["signature"].split()[1]
                require(
                    n != m["target"]
                    and sha(n) not in self.gate.names | self.gate.dev_hash
                    and not self.gate.in_holdout(e["signature"])
                    and not self.gate.in_holdout(e["module"]),
                    key,
                )
        fresh = m["outcome"] == "new"
        require(fresh == i["new"], key)
        if fresh:
            old = self.baseline
            require(
                i["program"] not in old["program"]
                and p not in old["registered"]
                and i["id"] not in old["id"]
                and i["type"] not in old["types"]
                and m["header"] not in old["headers"]
                and sha(m["target"]) not in old["names"],
                "prior " + key,
            )
            self.new.add(p)
            self.inc[t] += 1
        prompt = sha(canonical(row["messages"][:2]))
        pair = (prompt, sha(a.strip() if t == "whole" else canonical(a)))
        require(pair not in self.pairs, "duplicate prompt/answer")
        self.pairs.add(pair)
        self.seen.add(row["id"])
        self.labels[p].add(t)
        self.programs.add(i["program"])
        self.count[t] += 1
        return fresh


def stage(root):
    d = root / "data"
    S = Path(__file__).resolve().parent
    for f in ["exclusions.json", "baseline.json"]:
        if not (d / f).exists() or digest(S / "inputs" / f) != digest(d / f):
            (d / f).write_bytes((S / "inputs" / f).read_bytes())
    (d / "templates.json").write_bytes((root / "work/templates.json").read_bytes())
    src = Path(os.getenv("PHYS_REPO", S.parent / "upstream/physlib")).resolve()
    with (d / "jobs.jsonl").open("w") as f:
        for m in lines(d / "checked.jsonl"):
            if m["status"] != "ok":
                continue
            p = root / "work" / m.get("origin", "verify") / m["module"] / "jobs.json"
            require(digest(p) == m["outputs"]["jobs.json"], "job digest")
            q = rd(p)
            ok = [t["response"] for t in q if not t["rc"] and not t.get("failure")]
            f.write(canonical(dict(module=m["module"], ok=ok, jobs=q)) + "\n")
    manifests = []
    for m, v in sorted(rd(d / "graph.json")["nodes"].items()):
        b = (src / v["path"]).read_bytes()
        dest = d / "sources" / v["path"]
        require(sha(b) == v["source"], v["path"])
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.exists() or digest(dest) != v["source"]:
            dest.write_bytes(b)
        manifests.append(dict(path=v["path"], source=v["source"], module=m))
    return len(manifests)


def main(root):
    d = root / "data"
    summary = rd(d / "summary.json")
    if (d / "release.json").exists():
        for fn, h in rd(d / "release.json")["table_sha256"].items():
            require(digest(d / fn) == h, "Table modified: " + fn)
    machine = Machine(root)
    file = "train.messages.jsonl"
    for k in ["sft", "delta"]:
        require(digest(root / k / file) == summary["views"][k], k)
    with (
        (root / "delta" / file).open("rb") as delta,
        (root / "sft" / file).open("rb") as full,
    ):
        for raw, i in zip_longest(full, lines(d / "index.jsonl")):
            require(raw and i, "truncated")
            if machine.validate(json.loads(raw), i):
                require(raw == next(delta, None), "increment")
        require(next(delta, None) is None, "extra row")
    require(
        {p: set(v["tasks"]) for p, v in machine.parents.items()}
        == dict(machine.labels),
        "task manifest",
    )
    for label, c, u in [
        ("total", machine.count, len(machine.parents)),
        ("delta", machine.inc, len(machine.new)),
    ]:
        z = summary[label]
        require(
            dict(c) == z["tasks"]
            and u == z["parents"] == z["types"]
            and sum(c.values()) == z["rows"],
            label,
        )
    result = dict(
        verified=len(machine.seen),
        unique_pairs=len(machine.pairs),
        parents=len(machine.parents),
        increment=sum(machine.inc.values()),
        new_parents=len(machine.new),
        negatives=machine.neg,
        modules_with_rows=machine.files,
        complete=sum(len(t) == 5 for t in machine.labels.values()),
        programs=len(machine.programs),
        flags=0,
    )
    print(canonical(result))
    return result


if __name__ == "__main__":
    root = (
        Path(sys.argv[1]).resolve()
        if len(sys.argv) > 1
        else Path(os.getenv("FACTORY_HOME", Path(__file__).resolve().parent.parent))
    )
    if len(sys.argv) == 1:
        (root / "data/release.json").unlink(missing_ok=True)
        stage(root)
    z = main(root)
    if len(sys.argv) == 1:
        (root / "data/readback.json").write_text(canonical(z) + "\n")

"""Create, inspect and check a portable snapshot. No network calls and no Lean execution."""

from pathlib import Path
from collections import Counter, defaultdict
from itertools import zip_longest
import argparse, hashlib, json, re, tempfile
from contract import parse, make, assemble, require, sha, canonical

HERE = Path(__file__).resolve().parent
PROFILE = json.loads((HERE / "profiles.json").read_bytes())["phys"]
VERSION = "Lean " + PROFILE["toolchain"][1:] + "; Mathlib " + PROFILE["mathlib"] + "."
TEMPLATES = json.loads((HERE / "inputs/instructions.json").read_bytes())
DATA = "train.messages.jsonl"
INDEX = "provenance/index.jsonl"
AXIOMS = {"propext", "Quot.sound", "Classical.choice"}
HASH = re.compile(r"[a-f0-9]{64}")
BAD = re.compile(
    rb"(?<![A-Za-z0-9._/-])/(?:Users|home|private/tmp)/|-----BEGIN [A-Z ]*PRIVATE KEY-----|hf_[a-zA-Z0-9]{30,}|gh[pousr]_[A-Za-z0-9]{30,}|(?<![A-Za-z0-9])sk-[a-zA-Z0-9_-]{32,}",
    re.I,
)


def read(path):
    return json.loads(path.read_bytes())


def rows(path):
    with path.open("rb") as stream:
        for raw in stream:
            yield json.loads(raw)


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(2**20), b""):
            h.update(block)
    return h.hexdigest()


def render(t, q, a):
    return make(
        dict(
            task=t,
            input={k: v for k, v in q.items() if k not in ("task", "id")},
            answer=a,
        ),
        TEMPLATES,
        VERSION,
    )


def verify_task(i, q, a):
    t = i["task"]
    if t == "discover":
        b = i["bridge"]
        require(
            b["checked"]
            and b["used"]
            and len(q["goals"]) == 1
            and b["offset"] == len((q["context"] + q["proof_prefix"]).encode())
            and sha(q["goals"][0]) == b["goal"]
            and "p2_bridge" in a["continuation"],
            "bridge evidence",
        )
    elif t == "repair":
        n = i["negative"]
        require(
            n["reproduced"]
            and n["program"] == sha(q["context"] + q["broken_proof"])
            and len(q["diagnostic"]) == 1
            and n["first"] == sha(q["diagnostic"][0]),
            "negative evidence",
        )
    elif t == "resume":
        require(i["state"] == sha(canonical(q["goals"])), "state digest")
    elif t == "plan":
        require(i["signatures"] == sha(canonical(q["candidates"])), "signature digest")


class Summary:
    def __init__(self):
        self.ids = set()
        self.labels = defaultdict(set)
        self.files = set()
        self.types = {}
        self.programs = set()
        self.proofs = set()
        self.shapes = set()
        self.tasks = Counter()
        self.scope = Counter()
        self.methods = Counter()
        self.attribution = {}
        self.pairs = set()

    def add(self, row, i):
        t, q, a = parse(row, True)
        require(
            i["id"] == row["id"] and t == i["task"] and row == render(t, q, a),
            "instruction or ID",
        )
        require(i["program"] == sha(assemble(t, q, a)), "program")
        for field in [
            "id",
            "parent",
            "source",
            "type",
            "proof",
            "program",
            "receipt",
            "shape",
        ]:
            require(HASH.fullmatch(i[field]), field)
        p = i["parent"]
        require(
            i["module"].replace(".", "/") + ".lean" == i["path"]
            and i["module"].split(".")[0] in PROFILE["roots"],
            "module",
        )
        require(
            p
            == sha(
                canonical(
                    [PROFILE["repo"], PROFILE["revision"], i["path"], i["target"]]
                )
            ),
            "parent",
        )
        require(
            self.types.setdefault(i["type"], p) == p
            and self.attribution.setdefault(p, (i["type"], i["source"]))
            == (i["type"], i["source"]),
            "identity",
        )
        require(set(i["axioms"]) <= AXIOMS, "axiom")
        verify_task(i, q, a)
        pair = sha(canonical([t, q, a]))
        require(
            i["id"] not in self.ids
            and pair not in self.pairs
            and t not in self.labels[p],
            "duplicate",
        )
        self.ids.add(i["id"])
        self.pairs.add(pair)
        self.labels[p].add(t)
        self.files.add(i["path"])
        self.tasks[t] += 1
        self.scope[i["module"].split(".")[0]] += 1
        self.methods[i["method"]] += 1
        self.programs.add(i["program"])
        self.proofs.add(i["proof"])
        self.shapes.add(i["shape"])

    def result(self):
        require(
            self.ids and all("whole" in t for t in self.labels.values()),
            "empty or missing whole",
        )
        return dict(
            rows=len(self.ids),
            parents=len(self.labels),
            complete=sum(len(t) == 5 for t in self.labels.values()),
            types=len(self.types),
            modules=len(self.files),
            tasks=dict(self.tasks),
            scope=dict(self.scope),
            methods=dict(self.methods),
            programs=len(self.programs),
            proofs=len(self.proofs),
            shapes=len(self.shapes),
        )


def build(root, dest):
    d = root / "data"
    source = root / "sft" / DATA
    require(not dest.exists(), "target must be new")
    if (d / "release.json").exists():
        for name, h in read(d / "release.json")["table_sha256"].items():
            require(Path(name).name == name and digest(d / name) == h, "table " + name)
    stats = read(d / "summary.json")
    old = read(d / "readback.json")
    require(
        old["flags"] == 0
        and old["verified"] == stats["total"]["rows"]
        and stats["views"]["sft"] == digest(source),
        "prior audit",
    )
    graph = read(d / "graph.json")
    require(
        graph["revision"] == PROFILE["revision"]
        and graph["packages"]["mathlib"] == PROFILE["mathlib"],
        "upstream",
    )
    parents = {r["id"]: r for r in rows(d / "parents.jsonl")}
    jobs = {
        (r["module"], v["response"])
        for r in rows(d / "jobs.jsonl")
        for v in r["jobs"]
        if v["response"] in r["ok"] and not v["rc"] and not v.get("failure")
    }
    dest.parent.mkdir(parents=True, exist_ok=True)
    summary = Summary()
    last = None
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        out = Path(tmp) / "snapshot"
        (out / "provenance").mkdir(parents=True)
        with (out / DATA).open("wb") as train, (out / INDEX).open("wb") as index:
            for n, (row, i) in enumerate(
                zip_longest(rows(source), rows(d / "index.jsonl")), 1
            ):
                require(row and i and row["id"] == i["id"], f"index mismatch {n}")
                m = parents[i["parent"]]
                require(
                    not m["flags"]
                    and not i["flags"]
                    and (i["module"], i["receipt"]) in jobs,
                    "receipt",
                )
                require(
                    m["rev"] == PROFILE["revision"]
                    and (m["module"], m["target"], m["alpha_type"], m["sha"])
                    == (i["module"], i["target"], i["type"], i["source"]),
                    "source identity",
                )
                require(
                    graph["nodes"][m["module"]]["path"] == m["path"]
                    and m["path"] == m["module"].replace(".", "/") + ".lean"
                    and ".." not in m["path"],
                    "source path",
                )
                if last != m["module"]:
                    raw = (d / "sources" / m["path"]).read_bytes()
                    require(
                        sha(raw) == m["sha"] == graph["nodes"][m["module"]]["source"],
                        "source bytes",
                    )
                    last = m["module"]
                t, q, a = parse(row, True)
                code = assemble(t, q, a).encode()
                require(
                    code.startswith(raw[: m["assign_byte"]])
                    and sha(code) == i["program"],
                    "prefix",
                )
                if t != "discover":
                    require(
                        code == raw[: m["end_byte"]] and m["proof_term"] == i["proof"],
                        "source replay",
                    )
                new = render(t, q, a)
                require(assemble(*parse(new, True)).encode() == code, "proof changed")
                keep = {
                    k: i[k]
                    for k in (
                        "task",
                        "parent",
                        "module",
                        "target",
                        "source",
                        "program",
                        "proof",
                        "type",
                        "shape",
                        "receipt",
                        "method",
                        "axioms",
                        "negative",
                        "bridge",
                        "state",
                        "signatures",
                    )
                    if k in i
                }
                keep.update(id=new["id"], path=m["path"])
                summary.add(new, keep)
                a1, b1 = (
                    (canonical(new) + "\n").encode(),
                    (canonical(keep) + "\n").encode(),
                )
                require(
                    not BAD.search(a1) and not BAD.search(b1),
                    f"review sensitive string at line {n}",
                )
                train.write(a1)
                index.write(b1)
                if n % 10000 == 0:
                    print("checked", n, flush=True)
        counts = summary.result()
        for k in (
            "rows",
            "parents",
            "complete",
            "tasks",
            "types",
            "programs",
            "proofs",
            "shapes",
        ):
            require(counts[k] == stats["total"][k], "counts " + k)
        manifest = dict(
            schema="lean-proof-tasks/1",
            upstream=PROFILE,
            counts=counts,
            instructions_sha256=sha(canonical(TEMPLATES)),
            files={p: digest(out / p) for p in [DATA, INDEX]},
        )
        (out / "manifest.json").write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n"
        )
        out.rename(dest)
        print(canonical(counts))


def pairs(meta):
    if "subsets" not in meta:
        yield None, DATA, INDEX
        return
    require(set(meta["subsets"]) == set(PROFILE["roots"]), "invalid configurations")
    for name in PROFILE["roots"]:
        info = meta["subsets"][name]
        train = f"data/{name}/{DATA}"
        idx = f"provenance/{name}/index.jsonl"
        require(info["train"] == train and info["index"] == idx, "unexpected paths")
        yield name, train, idx


def validate_files(root, meta):
    sums = {}
    combined = {k: hashlib.sha256() for k in (DATA, INDEX)}
    for name, data, idx in pairs(meta):
        for k, p in [(DATA, data), (INDEX, idx)]:
            h = hashlib.sha256()
            with (root / p).open("rb") as f:
                for chunk in iter(lambda: f.read(2**20), b""):
                    h.update(chunk)
                    combined[k].update(chunk)
            sums[p] = h.hexdigest()
    require(sums == meta["files"], "file checksum")
    if "subsets" in meta:
        require(
            meta["concatenated_sha256"]
            == {k: v.hexdigest() for k, v in combined.items()},
            "original row order",
        )


def paired_rows(root):
    meta = read(root / "manifest.json")
    owners = {}
    for name, data, idx in pairs(meta):
        labels = defaultdict(set)
        counts = Counter()
        for v, i in zip_longest(rows(root / data), rows(root / idx)):
            require(v and i and v["id"] == i["id"], "misaligned")
            if name:
                p = i["parent"]
                require(
                    i["module"].split(".")[0] == name
                    and owners.setdefault(p, name) == name,
                    "subset mismatch",
                )
                labels[p].add(i["task"])
                counts[i["task"]] += 1
            yield v, i
        if name:
            ref = meta["subsets"][name]
            require(
                ref["rows"] == sum(counts.values()) == meta["counts"]["scope"][name]
                and ref["parents"] == len(labels)
                and ref["tasks"] == dict(counts)
                and ref["complete"] == sum(len(u) == 5 for u in labels.values()),
                "subset counts",
            )


def check(root):
    m = read(root / "manifest.json")
    require(
        m["schema"] == "lean-proof-tasks/1"
        and m["upstream"] == PROFILE
        and m["instructions_sha256"] == sha(canonical(TEMPLATES)),
        "manifest",
    )
    validate_files(root, m)
    summary = Summary()
    held = read(HERE / "inputs/public-hold.json") if "review" in m else {}
    if "review" in m:
        require(
            m["review"]["rules_sha256"] == sha(canonical(held))
            and sum(m["review"]["held_rows"].values()) + m["counts"]["rows"]
            == m["review"]["input_rows"],
            "hold audit",
        )
    blocked = {p[:-5].replace("/", ".") for p in held}
    for v, i in paired_rows(root):
        require(i and i["path"] not in held, "source on hold")
        if i["task"] == "plan" and held:
            require(
                not any(
                    c["module"] in blocked for c in parse(v, True)[1]["candidates"]
                ),
                "signature on hold",
            )
        require(v and i, "truncated")
        summary.add(v, i)
    require(summary.result() == m["counts"], "counts")
    print(canonical(summary.result()))


def show(root, target):
    found = 0
    for v, i in paired_rows(root):
        require(v and i and v["id"] == i["id"], "misaligned")
        if i["target"] != target:
            continue
        t, q, a = parse(v, True)
        if not found:
            print(i["module"], target, i["parent"])
        print(
            t,
            canonical(
                {k: v for k, v in q.items() if k not in ("id", "task", "context")}
            ),
            canonical(a),
        )
        found += 1
        if found == 5:
            break
    require(found, "unknown target")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    cmd = p.add_subparsers(dest="cmd", required=True)
    for name in ("build", "check", "show"):
        sub = cmd.add_parser(name)
        sub.add_argument("directory", type=Path)
        if name == "build":
            sub.add_argument("destination", type=Path)
        if name == "show":
            sub.add_argument("target")
    a = p.parse_args()
    if a.cmd == "build":
        build(a.directory, a.destination)
    elif a.cmd == "check":
        check(a.directory)
    else:
        show(a.directory, a.target)

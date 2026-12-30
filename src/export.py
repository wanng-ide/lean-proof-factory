"""Reconcile all successful modules in a fixed order. Never promote a failed or partial job."""

from engine import *
from contract import parse, assemble
from worker import TAGS
from lexer import decl
from teacher import request
from contextlib import ExitStack
import gzip, zipfile


def stat(items):
    t = Counter()
    types = set()
    parents = defaultdict(set)
    programs = set()
    proofs = set()
    shapes = set()
    for i in items:
        t[i["task"]] += 1
        parents[i["parent"]].add(i["task"])
        types.add(i["type"])
        programs.add(i["program"])
        proofs.add(i["proof"])
        shapes.add(i["shape"])
    return dict(
        rows=sum(t.values()),
        parents=len(parents),
        types=len(types),
        coverage=Counter(len(v) for v in parents.values()),
        tasks=t,
        complete=sum(len(v) == 5 for v in parents.values()),
        programs=len(programs),
        proofs=len(proofs),
        shapes=len(shapes),
    )


def write_card(path, o, kind):
    data = path / "train.messages.jsonl"
    atomic(path / ".gitattributes", (S / "inputs/attributes").read_bytes())
    atomic(
        path / "README.md",
        f"""---
language:
- en
tags:
- lean4
- theorem-proving
- math
---
# Physlib · local · {kind}

本地研究候选。{o["rows"]:,} 条示范，{o["parents"]:,} 个父定理，{o["complete"]:,} 个父题五类齐全。
源码为 {conf["remote"]} 的 {conf["revision"]}，覆盖 Physlib、PhyslibAlpha 和 QuantumInfo。
用 Lean {conf["toolchain"]}、Mathlib {conf["mathlib"]} 在原声明位置独立重放，检查证明依赖。默认不包含任何外部评测隔离表。
基于上游作者的形式化证明，改动包括切分、提取、桥接与合成错误。请在另行发布前核对上游许可证和署名。
使用 Riemann-8K-SFT 公开版的三文件及消息布局，保留空思考标签。任务分布、采样方案及训练效果不作等同声明。
请按父题和依赖家族拆分，禁止把本版整库视图与增量重复合并。使用时核对 SHA-256，并另行复核分发许可。

train.messages.jsonl SHA-256  {digest(data)}
""",
    )


def archive(dest, files):
    temp = dest.with_suffix(".tmp")
    with zipfile.ZipFile(
        temp, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=4, allowZip64=True
    ) as z:
        for fn, f in sorted(files.items()):
            entry = zipfile.ZipInfo(fn, (2026, 1, 1, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = (0o100755 if fn.endswith(".sh") else 0o100644) << 16
            with z.open(entry, "w", force_zip64=True) as out, f.open("rb") as src:
                shutil.copyfileobj(src, out, 1048576)
    os.replace(temp, dest)
    return dict(file=dest.name, bytes=dest.stat().st_size, sha256=digest(dest))


def main():
    graph = read(D / "graph.json")
    nodes = graph["nodes"]
    stages = {
        s: {r["module"]: r for r in rows(D / (s + ".jsonl"))}
        for s in ["build", "scan", "verify"]
    }
    for s, q in stages.items():
        require(set(q) == set(nodes), "incomplete " + s)
    milestones = {
        s: Counter(v["status"] for v in q.values()) for s, q in stages.items()
    }
    verified = stages["verify"]
    import isolate

    isolate.apply(nodes, verified)
    valids = []
    records = []
    issues = []
    attempts = defaultdict(Counter)
    inventory = []
    allcounts = Counter()
    base = {k: set(v) for k, v in read(S / "inputs/baseline.json").items()}
    with (D / "attempts.jsonl").open("w") as log:
        for m, v in sorted(nodes.items()):
            status = verified[m]
            p = folder(verified[m].get("origin", "verify"), m)
            b = (repo / v["path"]).read_bytes()
            require(sha(b) == v["source"], m)
            src = mask(b.decode())
            head = list(decl.finditer(src))
            cs = []
            unmatched = []
            if status["status"] == "ok":
                require(valid(status, status["key"], p), m)
                cs = list(rows(p / "candidates.jsonl"))
                records.extend(cs)
                valids.append(m)
                for a in rows(p / "attempts.jsonl"):
                    attempts[a["task"]][a["outcome"]] += 1
                    log.write(canonical(a) + "\n")
                allcounts.update(status["tasks"])
                for o in head:
                    pos = len(b.decode()[: o.start(1)].encode())
                    if not any(
                        t["begin_byte"] <= pos + 2 and pos < t["assign_byte"]
                        for t in cs
                    ):
                        unmatched.append(o.group(1))
            for s in stages:
                a = stages[s][m]
                if a["status"] in ("failed", "blocked"):
                    issues.append(
                        dict(
                            module=m,
                            stage=s,
                            reason=a["status"],
                            upstream=a.get("deps", []),
                            error=a.get("error", "")[-420:],
                        )
                    )
            inventory.append(
                dict(
                    module=m,
                    path=v["path"],
                    source=v["source"],
                    imports=v["imports"],
                    headers=v["headers"],
                    patterns=len(head),
                    unmatched=unmatched,
                    scanned=len(cs),
                    selected=status.get("parents", 0),
                    statuses={s: stages[s][m]["status"] for s in stages},
                )
            )
    require(len(records) > 0, "no declarations were evaluated")
    write(D / "modules.jsonl", inventory)
    write(D / "failures.jsonl", issues)
    chosen = {}
    types = set()
    headers = set()
    names = set()
    for r in sorted(
        records, key=lambda t: (-len(t["tasks"]), t["module"], t["begin_byte"], t["id"])
    ):
        why = list(r["flags"])
        pid = r["id"]
        if not why and "whole" not in r["tasks"]:
            why = ["no_whole"]
        if not why:
            if r["alpha_type"] in types:
                why = ["type_collision"]
            elif r["header"] in headers:
                why = ["statement_collision"]
            elif r["target"] in names:
                why = ["name_collision"]
        if why:
            r["outcome"] = why[0]
            continue
        types.add(r["alpha_type"])
        headers.add(r["header"])
        names.add(r["target"])
        if pid in base["parent"]:
            verdict = "in_baseline"
        elif pid in base["registered"]:
            verdict = "registered_only"
        elif r["alpha_type"] in base["types"]:
            verdict = "history_type"
        elif sha(r["target"]) in base["names"]:
            verdict = "history_name"
        elif r["header"] in base["headers"]:
            verdict = "history_statement"
        else:
            verdict = "new"
        r["outcome"] = verdict
        chosen[pid] = r
    write(D / "candidates.jsonl", records)
    write(D / "parents.jsonl", chosen.values())
    tallies = Counter(r["outcome"] for r in records)
    links = []
    seen = set()
    by_parent = defaultdict(set)
    full = B / "sft"
    new = B / "delta"
    for path in [full, new]:
        path.mkdir(exist_ok=True)
    prefix = "train.messages.jsonl"
    with ExitStack() as stack:
        dest = {
            x: stack.enter_context((x / (prefix + ".tmp")).open("wb"))
            for x in (full, new)
        }
        index = stack.enter_context((D / "index.jsonl").open("w"))
        tasks = stack.enter_context((D / "teacher-queue.jsonl").open("w"))
        for m in valids:
            p = folder(verified[m].get("origin", "verify"), m)
            jobs = read(p / "jobs.json")
            replies = {
                v["response"] for v in jobs if not v["rc"] and not v.get("failure")
            }
            with gzip.open(p / "rows.gz", "rb") as f:
                for line in f:
                    obj = json.loads(line)
                    i = obj["index"]
                    z = chosen.get(i["parent"])
                    if not z:
                        continue
                    row = obj["row"]
                    t, q, a = parse(row, True)
                    require(
                        i["receipt"] in replies
                        and i["program"] == sha(assemble(t, q, a))
                        and i["task"] == t
                        and i["module"] == m
                        and row["id"] == i["id"],
                        "replay evidence",
                    )
                    require(
                        i["id"] not in seen and t not in by_parent[z["id"]],
                        "duplicate row",
                    )
                    seen.add(i["id"])
                    by_parent[z["id"]].add(t)
                    i["new"] = z["outcome"] == "new"
                    raw = (canonical(row) + "\n").encode()
                    require(
                        not any(
                            b in raw
                            for b in [
                                b"/Users/",
                                b"/private/tmp/",
                                b"BEGIN PRIVATE KEY",
                            ]
                        ),
                        "internal path",
                    )
                    dest[full].write(raw)
                    if i["new"]:
                        require(
                            i["id"] not in base["id"]
                            and i["type"] not in base["type"]
                            and i["program"] not in base["program"],
                            "invalid historical overlap",
                        )
                        dest[new].write(raw)
                    if t == "whole" and i["new"] and len(z["tasks"]) < 5:
                        # Queue references only. No exposure of a reference proof.
                        tasks.write(
                            canonical(
                                dict(
                                    parent=z["id"],
                                    source=z["sha"],
                                    module=m,
                                    until=z["assign_byte"],
                                    missing=sorted(set(TAGS) - set(z["tasks"])),
                                )
                            )
                            + "\n"
                        )
                    index.write(canonical(i) + "\n")
                    links.append(
                        {
                            k: i[k]
                            for k in (
                                "type",
                                "parent",
                                "program",
                                "task",
                                "proof",
                                "shape",
                                "new",
                                "module",
                            )
                        }
                    )
    require(
        {p: set(v["tasks"]) for p, v in chosen.items()} == dict(by_parent),
        "unmatched parent",
    )
    total = stat(links)
    delta = stat(v for v in links if v["new"])
    require(
        total["parents"] == total["types"] and total["tasks"]["whole"] == len(chosen),
        "count mismatch",
    )
    summary = dict(
        total=total,
        delta=delta,
        stages=milestones,
        scanned=len(records),
        before_dedup=allcounts,
        candidates=tallies,
        attempts=attempts,
        modules=len(nodes),
        complete_modules=len(valids),
        edges=sum(len(v["imports"]) for v in nodes.values()),
        source=conf["revision"],
        teacher_enabled=False,
        scope={},
        views={},
        new_proof_fingerprints=len(
            {i["proof"] for i in links if i["new"]} - base["proof"]
        ),
    )
    for lib in conf["roots"]:

        def inside(v):
            return v["module"].split(".")[0] == lib

        summary["scope"][lib] = dict(
            modules=len([m for m in nodes if m.split(".")[0] == lib]),
            scanned=sum(inside(z) for z in records),
            total=stat(v for v in links if inside(v)),
            delta=stat(v for v in links if v["new"] and inside(v)),
        )
    for path, s, label in [
        (full, total, "整库去重视图"),
        (new, delta, "相对所配基线的新增父题"),
    ]:
        os.replace(path / (prefix + ".tmp"), path / prefix)
        write_card(path, s, label)
        summary["views"][path.name] = digest(path / prefix)
    save(D / "summary.json", summary)
    print(canonical(total), canonical(delta), flush=True)


if __name__ == "__main__":
    main()

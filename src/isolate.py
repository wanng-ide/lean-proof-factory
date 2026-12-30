"""Retry only declarations that failed as a group. Preserve the first-pass evidence."""

from engine import *
from worker import (
    parse_file,
    source,
    proposals,
    accept,
    replay,
    TAGS,
    assemble,
    Firewall,
)
import gzip


def retry_groups(m, v, base, dest, bad):
    raw = (repo / v["path"]).read_bytes()
    require(sha(raw) == v["source"], m)
    tpl = read(W / "templates.json")
    log = folder("scan", m) / "raw.gz"
    require(
        digest(log) == read(log.parent / "done.json")["outputs"]["raw.gz"],
        "scan mismatch",
    )
    with gzip.open(log, "rb") as f:
        events, meta = parse_file(f)
    db = {}
    gate = Firewall(read(S / "inputs/exclusions.json"), db, {v["source"]: raw})
    book = []
    rescued = []
    outcomes = {}
    accepted = defaultdict(set)
    seen = set()
    for e in events:
        z, seed, flags = source(m, v, raw, e, db, gate)
        pid = z["id"]
        if pid not in bad:
            continue
        require(not flags and pid not in seen, pid)
        seen.add(pid)
        bundles = []
        for i, r in enumerate(proposals(z, seed, meta.get(e["target"], {}), gate)):
            t = r["task"]
            k = TAGS[t] + sha(canonical([pid, i, t]))
            code = assemble(t, r["input"], r["answer"])
            require(
                code.encode()[: z["assign_byte"]] == raw[: z["assign_byte"]],
                "unexpected context",
            )
            variants = [dict(kind=k, code=code)]
            if t == "repair":
                broken = r["input"]["context"] + r["input"]["broken_proof"]
                variants.extend(dict(kind=tag + k, code=broken) for tag in ("N", "X"))
            bundles.append((dict(r, key=k), variants))

        def isolate(subset):
            if not subset:
                return
            target = dict(
                id=pid,
                name=z["target"],
                atByte=z["begin_byte"],
                variants=[a for r, vs in subset for a in vs],
            )
            ev, aux = replay(m, v, [target], dest, 1, book)
            if not ev and len(subset) > 1:
                cut = len(subset) // 2
                isolate(subset[:cut])
                isolate(subset[cut:])
                return
            for r, vs in subset:
                t = r["task"]
                k = r["key"]
                why, item = accept(r, z, ev, aux, gate, tpl)
                if not why and t in accepted[pid]:
                    why = "other_valid"
                if not why and t != "whole" and "whole" not in accepted[pid]:
                    why = "whole_rejected"
                if not why:
                    accepted[pid].add(t)
                    rescued.append(item)
                outcomes[k] = why or "kept"

        isolate([b for b in bundles if b[0]["task"] != "discover"])
        for bundle in bundles:
            if bundle[0]["task"] == "discover":
                isolate([bundle])
    require(seen == bad, "unidentified declaration")
    cs = list(rows(base / "candidates.jsonl"))
    ts = list(rows(base / "attempts.jsonl"))
    affected = set()
    for x in cs:
        if x["id"] in bad and accepted[x["id"]]:
            require("whole" in accepted[x["id"]] and not x["tasks"], "initial nonempty")
            x.update(flags=[], tasks=sorted(accepted[x["id"]]))
    for a in ts:
        if a["parent"] in bad:
            affected.add(a["key"])
            a["first_outcome"] = a["outcome"]
            a["outcome"] = outcomes[a["key"]]
    require(set(outcomes) == affected, "proposal mismatch")
    with (
        gzip.open(base / "rows.gz", "rb") as src,
        gzip.GzipFile(
            str(dest / "rows.gz"), mode="wb", compresslevel=3, mtime=0
        ) as out,
    ):
        shutil.copyfileobj(src, out)
        for o in rescued:
            out.write((canonical(o) + "\n").encode())
    write(dest / "candidates.jsonl", cs)
    write(dest / "attempts.jsonl", ts)
    save(dest / "jobs.json", read(base / "jobs.json") + book)
    out = {
        f: digest(dest / f)
        for f in ("rows.gz", "attempts.jsonl", "candidates.jsonl", "jobs.json")
    }
    return dict(
        extra=Counter(o["index"]["task"] for o in rescued),
        added=len(rescued),
        parent_count=len(bad),
        recovered=sum("whole" in s for s in accepted.values()),
        calls=sum(t["count"] for t in book),
        outcomes=Counter(outcomes.values()),
        outputs=out,
    )


def process(m, v, status):
    base = folder("verify", m)
    require(valid(status, status["key"], base), "inconsistent job")
    bad = {
        c["id"]
        for c in rows(base / "candidates.jsonl")
        if "execution_failed" in c["flags"]
    }
    if not bad:
        return None
    dest = folder("isolate", m)
    dest.mkdir(parents=True, exist_ok=True)
    key = sha(canonical([status["key"], status["outputs"], digest(Path(__file__))]))
    note = maybe(dest / "done.json")
    if valid(note, key, dest):
        return note
    a = retry_groups(m, v, base, dest, bad)
    note = dict(a, module=m, status="ok", key=key)
    save(dest / "done.json", note)
    return note


def apply(nodes, verified):
    todo = [m for m, r in verified.items() if r.get("attempt") and r["status"] == "ok"]
    results = []
    with ThreadPoolExecutor(
        min(capacity(int(os.getenv("WORKERS", "8"))) or 1, 3)
    ) as pool:
        work = {m: pool.submit(process, m, nodes[m], verified[m]) for m in todo}
        for m, job in work.items():
            try:
                a = job.result()
            except Exception as e:
                results.append(
                    dict(module=m, status="quarantined", error=type(e).__name__)
                )
                print("quarantined", m, repr(e), flush=True)
                continue
            if not a:
                continue
            results.append(a)
            r = verified[m]
            verified[m] = dict(
                r,
                outputs=a["outputs"],
                origin="isolate",
                tasks=dict(Counter(r["tasks"]) + Counter(a["extra"])),
                parents=r["parents"] + a["recovered"],
                records=r["records"] + a["added"],
            )
            print("isolated", m, a["recovered"], a["added"], flush=True)
    write(D / "isolate.jsonl", results)
    write(D / "checked.jsonl", [verified[m] for m in sorted(verified)])

"""One physically isolated, deterministic declaration job. No network or model."""

from engine import *
from scan import EXE, gzip
from terms import fingerprint
from contract import assemble, make, parse
from lexer import normalized, cleanstmt
from policy import Firewall
from routes import extract, cut, facts, corrupt
from functools import lru_cache

AX = {"Quot.sound", "propext", "Classical.choice"}
VER = "Lean " + conf["toolchain"][1:] + "; Mathlib " + conf["mathlib"] + "."
TAGS = {"whole": "W", "repair": "R", "resume": "U", "plan": "P", "discover": "D"}
BADDIAG = re.compile(
    "timeout|heartbeat|recursion depth|stack overflow|out of memory|interrupted|memory limit|/Users/|/private/tmp/|/home/",
    re.I,
)


def parse_file(f):
    meta = defaultdict(dict)
    events = []
    done = 0
    for line in f:
        tag, _, raw = line.partition(b" ")
        if tag == b"B4":
            x = json.loads(raw)
            if x.get("done"):
                done += 1
                continue
            if "target" not in x:
                raise ValueError(str(x.get("errors"))[:240])
            if x["kind"] == "source":
                field = raw.split(b'"closed":', 1)[1].split(b',"cpu_us":', 1)[0]
                require(json.loads(field) == x["closed"], "type field")
                x["type_sha"] = sha(field)
            events.append(x)
        if tag in [b"GUARD46", b"SIG44", b"STATE45", b"LIFT46", b"META48"]:
            d = json.loads(raw)
            k = d.get("kind", d.get("key"))
            meta[k][tag.decode()] = d
    require(done == 1, "incomplete Lean job")
    return events, meta


def invalid(e):
    if e["errors"]:
        return "lean_error"
    if not e["single"]:
        return "boundary"
    if not e["closed"] or not e["proof"]:
        return "empty_term"
    if not e["allowed"] or set(e["axioms"]) - AX:
        return "axioms"
    return ""


def dependencies(e):
    names = set(e["lemmas"] + e["localDeps"] + [j[0] for j in e["imported"]])
    names.update(re.findall(r"Lean[.]Expr[.]const \x60([^ \n\[]+)", e["proof"]))
    return names


def hints(z, m, gate):
    result = []
    for h in z.get("SIG44", {}).get("hints", []):
        name = h["name"]
        sig = "theorem " + name + " : " + h["signature"]
        if (
            h["used"]
            and h["module"]
            and name != m["target"]
            and sha(name) not in gate.names | gate.dev_hash
            and not re.search("[⋯…✝]", sig)
            and len(sig) < 4800
            and not gate.in_holdout(sig)
            and not gate.in_holdout(h["module"])
            and fingerprint(h["type"])[0]
            not in gate.types | gate.dt | {m["alpha_type"]}
        ):
            result.append(
                dict(key="L" + str(len(result)), module=h["module"], signature=sig)
            )
        if len(result) == 4:
            break
    return result


def source(m, v, b, e, db, gate):
    n = e["target"]
    p = sha(canonical([conf["repo"], conf["revision"], v["path"], n]))
    meta = dict(
        id=p,
        module=m,
        target=n,
        sha=v["source"],
        path=v["path"],
        rev=conf["revision"],
        begin_byte=e["start"],
        assign_byte=e["assign"],
        end_byte=e["end"],
        type_sha=e["type_sha"],
        repo="physlib",
        topic="/".join(v["path"].split("/")[:2]),
    )
    first = invalid(e)
    if n.startswith("_private."):
        return meta, None, ["private"]
    if first:
        return meta, None, [first]
    if not (0 <= e["start"] < e["assign"] < e["end"] <= len(b)):
        return meta, None, ["source_offset"]
    meta.update(
        alpha_type=fingerprint(e["closed"])[0], proof_term=fingerprint(e["proof"])[0]
    )
    db[p] = meta
    seed = dict(
        input=dict(context=b[: e["assign"]].decode()),
        answer=b[e["assign"] : e["end"]].decode(),
        task="whole",
        key="W" + p,
        profile="phys",
        parent=p,
        bank="train",
        source=p,
        repo="physlib",
        prior=sha(b[: e["end"]]),
        stage="expand_plan",
    )
    report = gate.gate(seed)
    meta["header"] = report["statement"]
    return meta, seed, sorted(set(report["flags"] + gate.dependency(dependencies(e))))


def proposals(m, v, z, gate):
    q = v["input"]
    y = v["answer"]
    p = v["parent"]

    def row(t, u, a, method):
        return dict(v, task=t, input=u, answer=a, method=method)

    yield row("whole", q, y, "source")
    sig = hints(z, m, gate)
    if sig:
        yield row("plan", dict(q, candidates=sig), dict(proof=y), "visible")
    bads = set()
    for second in (False, True):
        bad, method = corrupt(y, p, second)
        if bad != y and bad not in bads:
            bads.add(bad)
            yield row(
                "repair",
                dict(q, broken_proof=bad, diagnostic=[]),
                dict(proof=y),
                method,
            )
    direct = extract(v, z.get("STATE45", {}).get("states", []))
    for r in direct:
        if r["task"] == "resume":
            yield row("resume", r["input"], r["answer"], "infoTree")
    pool = [r for r in direct if r["task"] == "discover"]
    pool += list(cut(v, z.get("LIFT46", {}).get("states", [])))
    pool += list(facts(v, z.get("META48", {"terms": []})))
    used = set()
    for r in sorted(
        pool,
        key=lambda r: (
            r["stage"] != "expand_discover",
            r["rank"],
            r["method"] != "typed",
        ),
    ):
        a = r["answer"]
        if (
            re.fullmatch(r"[\w'.]+", a["proof"].strip())
            or "p2_bridge" not in a["continuation"]
        ):
            continue
        key = sha(canonical([r["input"]["proof_prefix"], a]))
        if key in used:
            continue
        used.add(key)
        yield row("discover", r["input"], a, r["stage"] + "." + r["method"])
        if len(used) >= conf["bridge_trials"]:
            break


def replay(m, v, targets, p, j, book):
    if not targets:
        return {}, {}
    q = p / "replay.json"
    log = p / "replay.log"
    spec = [dict(path=str(repo / v["path"]), modName=m, stopAt=0, targets=targets)]
    save(q, spec)
    env = environment()
    if j:
        env["LEAN_NUM_THREADS"] = "1"
    r = measure([EXE, q, *conf["flags"]], env, log, 1350 if j else 780)
    ev = {}
    aux = {}
    r.update(
        request=digest(q),
        response=digest(log),
        count=sum(len(t["variants"]) for t in targets),
    )
    book.append(r)
    try:
        require(r["rc"] == 0, "checker exit " + str(r["rc"]))
        with log.open("rb") as f:
            records, aux = parse_file(f)
        ev = {e["kind"]: e for e in records}
        require(
            set(ev) == {x["kind"] for t in targets for x in t["variants"]}
            and len(ev) == len(records),
            "incomplete or duplicate results",
        )
        for k in ev:
            ev[k]["receipt"] = r["response"]
    except (ValueError, KeyError, IndexError) as ex:
        r["failure"] = str(ex)[:350]
        if not j:
            raise
        if len(targets) > 1:
            idx = len(targets) // 2
            a, x = replay(m, v, targets[:idx], p, j, book)
            b, y = replay(m, v, targets[idx:], p, j, book)
            return {**a, **b}, {**x, **y}
        return {}, {}
    q.unlink(missing_ok=True)
    log.unlink(missing_ok=True)
    return ev, aux


def accept(r, m, ev, aux, gate, instr):
    t = r["task"]
    q = r["input"]
    a = r["answer"]
    k = r["key"]
    e = ev.get(k)
    if not e:
        return "execution_failed", None
    if invalid(e):
        return invalid(e), None
    if (e["start"], e["assign"], e["target"], e["id"]) != (
        m["begin_byte"],
        m["assign_byte"],
        m["target"],
        m["id"],
    ):
        return "target_change", None
    typ = fingerprint(e["closed"])[0]
    if typ != m["alpha_type"]:
        return "type_change", None
    term, shape, _ = fingerprint(e["proof"])
    if t != "discover" and term != m["proof_term"]:
        return "term_change", None
    code = assemble(t, q, a)
    if e["end"] != len(code.encode()):
        return "end_offset", None
    d = dict(
        key=k,
        parent=m["id"],
        task=t,
        method=r["method"],
        program=sha(code),
        type=typ,
        proof=term,
        shape=shape,
        receipt=e["receipt"],
        axioms=e["axioms"],
        deps=sorted(dependencies(e)),
        source=m["sha"],
        module=m["module"],
        target=m["target"],
    )
    if t == "repair":
        n = ev["N" + k]
        rep = ev["X" + k]
        if not n["errors"]:
            return "corruption_solved", None
        diag = n["errors"][:1]
        if BADDIAG.search(diag[0]):
            return "unstable_diagnostic", None
        if diag != rep["errors"][:1]:
            return "first_error_drift", None
        q["diagnostic"] = diag
        d["negative"] = dict(
            program=sha(q["context"] + q["broken_proof"]),
            first=sha(diag[0]),
            reproduced=True,
        )
    if t == "plan":
        if hints(aux.get(k, {}), m, gate) != q["candidates"]:
            return "signature_drift", None
        d["signatures"] = sha(canonical(q["candidates"]))
    if t == "resume":
        states = aux.get(k, {}).get("STATE45", {}).get("states", [])
        offset = (
            len((q["context"] + q["proof_prefix"]).encode())
            + len(a["completion"])
            - len(a["completion"].lstrip(" "))
        )
        if not any(s["b"] == offset and [s["before"]] == q["goals"] for s in states):
            return "state_drift", None
        d["state"] = sha(canonical(q["goals"]))
    if t == "discover":
        j = aux.get(k, {}).get("GUARD46")
        if not e["used"]:
            return "unused_bridge", None
        if not j or not j["prop"] or j["same"] or j["truth"] or j["assumption"]:
            return "trivial_or_unobserved", None
        if j["offset"] != len((q["context"] + q["proof_prefix"]).encode()):
            return "guard_offset", None
        q["goals"] = [j["goal"]]
        d["bridge"] = dict(
            used=True, offset=j["offset"], goal=sha(j["goal"]), checked=True
        )
    try:
        row = make(r, instr, VER)
        task, q2, a2 = parse(row, True)
        require(assemble(task, q2, a2) == code and task == t, "drift")
        g = gate.gate(dict(r, input=q2, answer=a2))
        if g["flags"]:
            return g["flags"][0], None
        if g["program"] != d["program"]:
            return "digest_drift", None
    except (ValueError, KeyError, IndexError):
        return "format", None
    flags = gate.dependency(d["deps"])
    if flags:
        return flags[0], None
    d.update(id=row["id"], flags=[])
    return "", dict(index=d, row=row)


def mine(m, v, p, log, j):
    b = (repo / v["path"]).read_bytes()
    require(sha(b) == v["source"], "source changed")
    instr = read(W / "templates.json")
    db = {}
    gate = Firewall(read(S / "inputs/exclusions.json"), db, {v["source"]: b})
    with gzip.open(log, "rb") as f:
        events, meta = parse_file(f)
    report = []
    targets = []
    attempts = []
    trials = {}
    definitions = set()
    for e in events:
        z, seed, flags = source(m, v, b, e, db, gate)
        pid = z["id"]
        z["flags"] = flags
        report.append(z)
        if flags:
            continue
        if pid in definitions:
            z["flags"] = ["duplicate_declaration"]
            continue
        definitions.add(pid)
        variants = []
        for i, r in enumerate(proposals(z, seed, meta.get(e["target"], {}), gate)):
            t = r["task"]
            k = TAGS[t] + sha(canonical([pid, i, t]))
            code = assemble(t, r["input"], r["answer"])
            require(
                code.encode()[: z["assign_byte"]] == b[: z["assign_byte"]],
                "prefix changed",
            )
            variants.append(dict(kind=k, code=code))
            if t == "repair":
                bad = r["input"]["context"] + r["input"]["broken_proof"]
                for tag in ["N", "X"]:
                    variants.append(dict(kind=tag + k, code=bad))
            trials[k] = dict(r, key=k)
        targets.append(
            dict(id=pid, name=z["target"], atByte=z["begin_byte"], variants=variants)
        )
    book = []
    ev, aux = replay(m, v, targets, p, j, book)
    chosen = defaultdict(set)
    counts = Counter()
    with gzip.GzipFile(str(p / "rows.gz"), mode="wb", compresslevel=3, mtime=0) as out:
        for k, r in trials.items():
            pid = r["parent"]
            z = db[pid]
            t = r["task"]
            reason, item = accept(r, z, ev, aux, gate, instr)
            if not reason and t in chosen[pid]:
                reason = "other_valid"
            if not reason and t != "whole" and "whole" not in chosen[pid]:
                reason = "whole_rejected"
            if not reason:
                chosen[pid].add(t)
                counts[t] += 1
                out.write((canonical(item) + "\n").encode())
            elif t == "whole":
                z["flags"] = [reason]
            err = ev.get(k, {}).get("errors") or []
            attempts.append(
                dict(
                    parent=pid,
                    key=k,
                    task=t,
                    method=r["method"],
                    outcome=reason or "kept",
                    **(dict(error=err[0][:300]) if err else {}),
                )
            )
    for a in report:
        a["tasks"] = sorted(chosen[a["id"]])
    write(p / "candidates.jsonl", report)
    write(p / "attempts.jsonl", attempts)
    save(p / "jobs.json", book)
    save(
        p / "counts.json",
        dict(
            tasks=counts,
            records=sum(counts.values()),
            scanned=len(events),
            parents=counts["whole"],
            lean_calls=sum(t["count"] for t in book),
            complete=sum(len(x) == 5 for x in chosen.values()),
            peak=max([t["rss"] for t in book] or [0]),
        ),
    )


if __name__ == "__main__":
    m = sys.argv[1]
    p = Path(sys.argv[2]).resolve()
    p.mkdir(exist_ok=True, parents=True)
    mine(m, read(D / "graph.json")["nodes"][m], p, Path(sys.argv[3]), int(sys.argv[4]))
    print(canonical(read(p / "counts.json")))

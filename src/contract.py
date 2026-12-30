"""Pure stdlib decoder for the released JSONL. Never executes Lean or reads hidden traces."""

import json, hashlib, re, sys
from pathlib import Path
from collections import Counter, defaultdict

FENCE = chr(96) * 3
MARK = "Task input (data):\n"
SEP = "</think>"
WRAP = "<think></think>\n\n"
FIELDS = {
    "plan": ("candidates",),
    "resume": ("proof_prefix", "goals"),
    "discover": ("proof_prefix", "goals"),
    "repair": ("broken_proof", "diagnostic"),
}
RET = {
    "plan": {"proof"},
    "resume": {"completion"},
    "discover": {"proposition", "proof", "continuation"},
    "repair": {"proof"},
}


def sha(s):
    return hashlib.sha256(s if isinstance(s, bytes) else s.encode()).hexdigest()


def canonical(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def require(cond, msg):
    if not cond:
        raise ValueError(msg)


def parse(d, local=False):
    i = d["id"]
    ms = d["messages"]
    require(
        set(d) == {"id", "messages"} and re.fullmatch("[0-9a-f]{64}", i), "outer id"
    )
    require(
        [x["role"] for x in ms] == ["system", "user", "assistant"]
        and all(
            set(x) == {"role", "content"} and isinstance(x["content"], str) for x in ms
        ),
        i,
    )
    s, u, y = (m["content"] for m in ms)
    require(
        y.startswith("<think>") and SEP in y and y.rsplit(SEP, 1)[-1].strip(),
        "answer " + i,
    )
    if local:
        require(y.startswith(WRAP) and i == sha(canonical(ms)), i)
    a = y.rsplit(SEP, 1)[1]
    if a.startswith("\n\n"):
        a = a[2:]
    if "process task" not in s:
        require(u.startswith(FENCE + "lean\n") and u.endswith("?PROOF\n" + FENCE), i)
        return "whole", {"context": u[8:-10]}, a
    inst, txt = u.split(MARK, 1)
    q = json.loads(txt)
    t = q["task"]
    obj = json.loads(a)
    require(
        set(q) == set(FIELDS[t]) | {"id", "context", "task"}
        and isinstance(q["id"], str)
        and len(q["id"]) == 22,
        i,
    )
    require(
        set(obj) == RET[t]
        and all(isinstance(v, str) and v.strip() for v in obj.values()),
        i,
    )
    for k, v in q.items():
        if k in ("goals", "candidates", "diagnostic"):
            require(isinstance(v, list) and v, i)
            if k == "candidates":
                require(
                    all(
                        set(x) == {"key", "module", "signature"}
                        and all(isinstance(z, str) and z.strip() for z in x.values())
                        for x in v
                    ),
                    i,
                )
            else:
                require(all(isinstance(z, str) and z.strip() for z in v), i)
        else:
            require(isinstance(v, str), i)
    if t == "discover":
        require("p2_bridge" in inst and "continuation" in inst, i)
    if local:
        require(
            q["id"] == sha(canonical({k: v for k, v in q.items() if k != "id"}))[:22], i
        )
    return t, q, obj


def assemble(t, q, a):
    if t == "whole":
        return q["context"] + a
    if t == "discover":
        part = (
            "have p2_bridge : ("
            + a["proposition"]
            + " : Prop) := "
            + a["proof"]
            + a["continuation"]
        )
    else:
        part = a["completion" if t == "resume" else "proof"]
    return q["context"] + q.get("proof_prefix", "") + part


def make(v, tmpl, version):
    t = v["task"]
    q = dict(v["input"])
    a = v["answer"]
    s, instr = tmpl[t]
    if t == "whole":
        if not q["context"][-1].isspace() and a.startswith(" "):
            q["context"] += " "
            a = a[1:]
        u = FENCE + "lean\n" + q["context"] + "?PROOF\n" + FENCE
    else:
        q["task"] = t
        q["id"] = sha(canonical(q))[:22]
        u = instr + MARK + json.dumps(q, sort_keys=True, ensure_ascii=False)
        a = json.dumps(a, ensure_ascii=False, indent=2)
        s = re.sub(r"Lean 4[.0-9]+; Mathlib [0-9a-f]+\.", lambda _: version, s)
    ms = [
        dict(role=r, content=c)
        for r, c in zip(("system", "user", "assistant"), (s, u, WRAP + a))
    ]
    d = dict(id=sha(canonical(ms)), messages=ms)
    parse(d, True)
    return d


def audit(stream, local):
    seen = set()
    ids = defaultdict(set)
    tasks = Counter()
    pairs = set()
    wrappers = Counter()
    h = hashlib.sha256()
    for line in stream:
        h.update(line)
        z = json.loads(line)
        t, q, y = parse(z, local)
        i = z["id"]
        require(i not in seen, i)
        seen.add(i)
        msg = z["messages"]
        p = sha(msg[0]["content"] + "\0" + msg[1]["content"])
        answer = sha(
            y.strip() if isinstance(y, str) else canonical({k: v for k, v in y.items()})
        )
        ids[t, p].add(answer)
        tasks[t] += 1
        pairs.add((p, answer))
        wrappers["empty" if msg[2]["content"].startswith(WRAP) else "nonempty"] += 1
    return dict(
        sha256=h.hexdigest(),
        tasks=tasks,
        records=len(seen),
        prompts=len(ids),
        prompt_final_pairs=len(pairs),
        distinct_final=sum(len(v) > 1 for v in ids.values()),
        trace=wrappers,
    )


if __name__ == "__main__":
    with open(sys.argv[1], "rb") as f:
        print(
            json.dumps(audit(f, "--public-reference" not in sys.argv), sort_keys=True)
        )

"""Shared generic rules for local subterms and lifted states."""

import re, textwrap
from lexer import normalized, mask
from contract import sha, canonical as dump


def spawn(v, stage, task, q, a, **info):
    d = {f: v[f] for f in ("parent", "repo", "profile", "prior", "source", "bank")}
    k = {"plan": "P", "repair": "Q", "discover": "D", "resume": "U", "probe": "H"}[task]
    return dict(
        d,
        stage=stage,
        key=k + sha(dump([stage, v["source"], task, q, a])),
        task=task,
        input=q,
        answer=a,
        **info,
    )


def clean_type(t):
    return (
        len(t) < 2600
        and bool(t.strip())
        and not re.search(r"⋯|…|✝|\?m\.|sorryAx|p2_bridge", t)
    )


def split_step(step, decl):
    # Parse only the binder immediately inside the exact tactic range.
    if ":=" not in step:
        return None
    lhs, rhs = step[4:].split(":=", 1)
    lhs = lhs.strip()
    rhs = rhs.lstrip()
    n = decl["name"]
    if not re.fullmatch(r"[\w']+", n) or n in ["_", "p2_bridge"] or not rhs:
        return None
    if lhs.startswith(n) and (lhs == n or lhs[len(n)] in " :({["):
        lhs = lhs[len(n) :].strip()
    elif n != "this":
        return None
    if not lhs:
        return n, rhs, None
    if lhs.startswith(":"):
        return n, rhs, lhs[1:].strip()
    r = re.fullmatch(r"(\(.+?\))\s*:\s*(.+)", lhs, re.S)
    if not r:
        return None
    return n, "fun " + r[1] + " => " + rhs, "∀ " + r[1] + ", " + r[2]


def rename(t, n):
    pat = r"(?<![\w'.])" + re.escape(n) + r"(?![\w'])"
    try:
        body = mask(t)
    except ValueError:
        return t
    for match in reversed(list(re.finditer(pat, body))):
        t = t[: match.start()] + "p2_bridge" + t[match.end() :]
    return t


def extract(v, states):
    # Body offsets are UTF-8 byte offsets, not Python character positions.
    ctx = v["input"]["context"]
    a = v["answer"]
    y = a if isinstance(a, str) else a["proof"]
    start = len(ctx.encode())
    data = y.encode()
    suffix = []
    choices = []
    seen = set()
    for entry in states:
        b = entry["b"] - start
        e = entry["e"] - start
        if (
            b < 0
            or e > len(data)
            or not entry["before"].strip()
            or "⊢" not in entry["before"]
        ):
            continue
        try:
            pre = data[:b].decode()
            step = data[b:e].decode()
            tail = data[e:].decode()
        except UnicodeDecodeError:
            continue
        if "p2_bridge" in pre:
            continue
        indent = pre.rsplit("\n", 1)[-1]
        if (
            v["stage"] == "expand_plan"
            and pre.lstrip().startswith("by")
            and not indent.strip()
            and len(indent) >= 1
            and len(normalized(pre).split()) >= 2
        ):
            t = step + tail
            if (
                t.strip()
                and not t.startswith(("·", "|", "--", "/-", ";", "<;>"))
                and len(t) > 2
            ):
                # Real, non-initial tactic. Leave the first space of the completion intact.
                x = dict(
                    context=ctx,
                    proof_prefix=pre[: -len(indent)],
                    goals=[entry["before"]],
                )
                r = spawn(
                    v,
                    "expand_resume",
                    "resume",
                    x,
                    dict(completion=indent + t),
                    trace=v["key"],
                    offset=entry["b"],
                    goals=entry["goals"],
                )
                if r["key"] not in seen:
                    suffix.append(((len(indent), abs(b / len(data) - 0.5), -e, b), r))
                    seen.add(r["key"])
        if not entry["have"] or not step.startswith("have ") or not tail.strip():
            continue
        if v["stage"] == "reg_probe" and entry["b"] != v["at"]:
            continue
        for d in entry["decl"]:
            parts = split_step(step, d)
            if not parts:
                continue
            name, proof, typed = parts
            cont = rename(tail, name)
            if not d["prop"]:
                if indent.strip():
                    continue
                proof = "⟨" + proof + "⟩"
                cont = "\n" + indent + "obtain ⟨" + name + "⟩ := p2_bridge" + tail
            q = dict(context=ctx, proof_prefix=pre, goals=[entry["before"]])
            outputs = []
            forms = [("source", typed)] if typed else []
            forms += list(zip(["pretty", "typed", "full", "unfolded"], d["forms"]))
            for method, prop in forms:
                if not prop or not clean_type(prop):
                    continue
                if not d["prop"]:
                    prop = "Nonempty (" + prop + ")"
                a = dict(proposition=prop, proof=proof, continuation=cont)
                group = {
                    "reg_probe": "reg_generated",
                    "gap_probe": "gap_discover",
                    "expand_plan": "expand_discover",
                }[v["stage"]]
                x = spawn(
                    v,
                    group,
                    "discover",
                    q,
                    a,
                    trace=v["key"],
                    offset=entry["b"],
                    finish=entry["e"],
                    method=method,
                    nonempty=not d["prop"],
                    goals=entry["goals"],
                )
                if x["key"] not in seen:
                    outputs.append(x)
                    seen.add(x["key"])
            if outputs:
                choices.append(
                    (
                        (
                            "p2_bridge" not in cont,
                            not d["prop"],
                            typed is None,
                            len(indent),
                            b,
                        ),
                        outputs,
                    )
                )
    result = []
    if suffix:
        result.append(min(suffix, key=lambda pair: pair[0])[1])
    limit = 6 if v["stage"] == "gap_probe" else 2
    for rank, (_, group) in enumerate(sorted(choices, key=lambda p: p[0])[:limit]):
        for r in group:
            r["rank"] = rank
            result.append(r)
    return result


def corrupt(y, p, second=False):
    # Use a proper tactic prefix so the diagnostic concerns the proof, not an unknown placeholder.
    if not second and y.lstrip().startswith("by"):
        choices = list(
            re.finditer(
                r"(?m)^([ ]{2,})(have|exact|apply|rw|obtain|refine|simpa|simp|calc|constructor|linarith|nlinarith|ring|rfl|intro|unfold|rcases|show|ext|induction|filter_upwards)\b",
                y,
            )
        )
        if choices:
            top = [x for x in choices if len(x[1]) == min(len(u[1]) for u in choices)]
            split = top[max(0, len(top) // 2)]
            before = y[: split.start()]
            names = re.findall(r"(?m)^ +have +([\w']+)\b", before)
            options = ["assumption", "rfl", "constructor"]
            if names and int(p[:4], 16) % 2 == 0:
                act = "exact " + names[-1]
            else:
                act = options[int(p[:4], 16) % len(options)]
            return before + split[1] + act, act.split()[0]
    return " by\n  exact True.intro", "type_mismatch"


def block(tail, pad):
    return "\n".join(
        (pad + l if l.strip() else "") for l in textwrap.dedent(tail).splitlines()
    ).rstrip()


def proposal(v, s, prop, body, rest, method, rank, end):
    n = len(v["input"]["context"].encode())
    pre = v["answer"].encode()[: s["b"] - n].decode()
    q = dict(context=v["input"]["context"], proof_prefix=pre, goals=[s["before"]])
    a = dict(proposition=prop, proof=body, continuation=rest)
    return spawn(
        v,
        "bridge",
        "discover",
        q,
        a,
        trace=v["key"],
        offset=s["b"],
        finish=end,
        method=method,
        rank=rank,
    )


def cut(v, ts):
    y = v["answer"].encode()
    n = len(v["input"]["context"].encode())
    table = {s["b"]: s for s in ts}
    top = {}
    for s in ts:
        pre = y[: s["b"] - n].decode()
        pad = pre.split("\n")[-1]
        if (
            not pre.strip().startswith("by")
            or not pad
            or pad.strip()
            or s["goals"] != 1
        ):
            continue
        top[s["b"]] = pad
    for st in ts:
        b = st["b"]
        j = b - n
        if b not in top:
            continue
        for pair in st["pairs"]:
            a = pair["from"]
            if a not in top or pair["same"] or a >= b:
                continue
            pad = top[a]
            pad2 = top[b]
            before = table[a]
            if len(pad2) < len(pad):
                continue
            head = y[a - n : j].decode().rstrip()
            tail = y[j:].decode()
            if tail.startswith(("|", "·", "--")) or head.startswith(("|", "·")):
                continue
            if not head.strip() or not tail.strip():
                continue
            names = pair["names"]
            ns = [
                "tmp" + str(i) if name == "_" else name for i, name in enumerate(names)
            ]
            if any(not re.fullmatch(r"[\w']+", t) for t in ns):
                continue
            mid = pad + "  "
            pr = (
                "by\n"
                + (mid + "intro " + " ".join(ns) + "\n" if ns else "")
                + block(pad2 + tail, mid)
            )
            closes = ["exact p2_bridge"]
            if ns:
                closes = ["apply p2_bridge <;> assumption"]
                if "_" not in names:
                    closes.insert(0, "exact p2_bridge " + " ".join(ns))
            for idx, form in enumerate(pair["forms"]):
                if (
                    form in pair["forms"][:idx]
                    or any(c in form for c in "✝⋯…?")
                    or len(form) > 950
                ):
                    continue
                for jx, close in enumerate(closes):
                    rank = (
                        len(form)
                        + len(pr) // 3
                        + idx * 45
                        + jx * 12
                        + len(ns) * 9
                        + len(head) // 6
                    )
                    yield proposal(
                        v,
                        before,
                        form,
                        pr,
                        "\n" + pad + head + "\n" + pad2 + close,
                        ["pretty", "typed", "full", "unfold"][idx],
                        rank,
                        b,
                    )


def facts(v, t):
    c = v["input"]["context"]
    n = len(c.encode())
    y = v["answer"].encode()
    for term in t["terms"]:
        a, b = term["b"] - n, term["e"] - n
        if not 0 <= a < b <= len(y):
            continue
        raw = y[a:b].decode()
        if len(raw) > 460 or "sorry" in raw or "\n" in raw or not raw.strip():
            continue
        first = y[:a].decode()
        after = y[b:].decode()
        if first and (first[-1].isalnum() or first[-1] in "._'"):
            continue
        if after and (after[0].isalnum() or after[0] in "_'"):
            continue
        line = first.rsplit("\n", 1)[-1]
        pad = line[: len(line) - len(line.lstrip())]
        if y.lstrip().startswith(b"by") and "\n" in first and pad:
            pre = first[: len(first) - len(line)] + pad
            tail = "\n" + line + "p2_bridge" + after
        else:
            pre = " by\n  "
            tail = "\n  exact " + (first + "p2_bridge" + after).lstrip()
        direct = bool(re.fullmatch(r"[\w'.]+", raw))
        for i, s in enumerate(term["forms"]):
            if s in term["forms"][:i] or any(x in s for x in "?…⋯✝") or len(s) > 990:
                continue
            name = ["pretty", "typed", "full", "explicit"][i]
            rank = (125 if direct else 0) + i * 38 + len(s) // 2 + len(raw) // 4
            yield spawn(
                v,
                "term",
                "discover",
                dict(context=c, proof_prefix=pre, goals=[]),
                dict(proposition=s, proof=raw, continuation=tail),
                method=("lemma_" if direct else "app_") + name,
                trace=v["key"],
                rank=rank,
                offset=len((c + pre).encode()),
                finish=term["e"],
            )

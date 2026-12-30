"""Optional local exclusion filters. The public defaults contain no evaluation items."""

import collections as co, re
from functools import lru_cache
from contract import require as check, sha, assemble
from lexer import normalized, cleanstmt, grams


def family(r):
    if r["repo"] in ("flt", "connf"):
        return ".".join(r["module"].split(".")[:2])
    if r["repo"] == "mathlib":
        return ".".join(r["module"].split(".")[:3])
    return None


class Filter:
    def __init__(self, block=None):
        self.names = set()
        self.types = set()
        self.answers = set()
        self.headers = set()
        self.by = {}
        self.post = co.defaultdict(set)
        self.long = co.defaultdict(list)
        for i, t in enumerate(block["held"]):
            self.names.add(t["name"])
            self.types.update((t["alpha_type"], t["type_sha"]))
            self.answers.add(t["proof"])
            self.headers.add(t["statement_key"])
            self.by[i] = set(t["grams"])
            for g in t["grams"]:
                self.post[g].add(i)
            for h, n, d in t["long"]:
                self.long[h].append((n, d))
        self.dt = set()
        self.dn = set()
        self.dp = set()
        self.dt.update(block["types"])
        self.families = set(block["families"])
        self.dev_hash = set(block["dev_hash"])
        self.dp.update(block["dp"])

    def long_in(self, v):
        for i in range(len(v) - 9):
            key = sha(" ".join(v[i : i + 10]))
            for n, d in self.long.get(key, ()):
                if sha(" ".join(v[i : i + n])) == d:
                    return True
        return False

    def reasons(self, m, b, body, has_long):
        r = []
        t = {m["alpha_type"], m["type_sha"]}
        if sha(m["target"]) in self.names:
            r.append("held_name")
        if t & self.types:
            r.append("held_type")
        if hasattr(self, "families"):
            if family(m) in self.families:
                r.append("dev_family")
        if sha(m["target"]) in self.dev_hash or t & self.dt or m["id"] in self.dp:
            r.append("dev")
        h = cleanstmt(b[m["begin_byte"] : m["assign_byte"]].decode())
        if sha(h) in self.headers:
            r.append("held_header")
        g = {sha(" ".join(z))[:24] for z in grams(h)}
        for j in set().union(*(self.post[a] for a in g)):
            o = self.by[j]
            if 5 * len(g & o) >= 4 * len(g | o):
                r.append("near_header")
                break
        if sha(normalized(body)) in self.answers:
            r.append("held_answer")
        if has_long:
            r.append("held_long")
        return sorted(r)

    def dependency(self, deps):
        return sorted(
            (["held_dep"] if any(sha(n) in self.names for n in deps) else [])
            + (["dev_dep"] if any(sha(n) in self.dev_hash for n in deps) else [])
        )


BAN = re.compile(
    r"\b(?:admit|sorry|native_decide|run_tac|axiom|unsafe|run_cmd)\b|#eval"
)


class Firewall(Filter):
    def __init__(self, inputs, db, ctx):
        super().__init__(inputs)
        self.db = db
        self.ctx = ctx
        self.archived = set(inputs["archived"])

    @lru_cache(40000)
    def in_holdout(self, t):
        return self.long_in(normalized(t).split())

    def gate(self, r):
        k = r["key"]
        m = self.db[r["parent"]]
        q = r["input"]
        a = r["answer"]
        t = r["task"]
        code = (
            assemble(t, q, a)
            if not k.startswith("H")
            else q["context"] + q["proof_prefix"] + a
        )
        b = self.ctx[m["sha"]]
        c = code.encode()
        off = m["assign_byte"]
        check(c[:off] == b[:off], k)
        body = c[off:].decode()
        nb = normalized(body)
        v = nb.split()
        pre = b[:off].decode()
        # Match in the joined input, including spans crossing the assignment boundary.
        h = (
            self.in_holdout(pre)
            or self.in_holdout(body)
            or self.long_in(normalized(pre).split()[-9:] + v)
        )
        tags = self.reasons(m, b, body, h)
        if m["alpha_type"] in self.archived:
            tags.append("archived")
        if BAN.search(nb):
            tags.append("forbidden")
        if m["target"] in ("", "_"):
            tags.append("empty_target")
        aux = [
            s
            for f in ("goals", "diagnostic")
            for s in q.get(f, [])
            if isinstance(s, str)
        ]
        if k.startswith("H"):
            aux = [q["goals"]]
        if "broken_proof" in q:
            aux.append(q["broken_proof"])
        if any(self.in_holdout(s) for s in aux):
            tags.append("held_in_question")
        if t == "resume" and sha(normalized(a["completion"])) in self.answers:
            tags.append("held_suffix")
        if (
            t == "discover"
            and not k.startswith("H")
            and sha(normalized(a["proposition"])) in self.headers
        ):
            tags.append("held_bridge")
        if t == "repair" and q["broken_proof"] == a["proof"]:
            tags.append("identical_repair")
        if t in ("resume", "discover") and not k.startswith("H"):
            suffix = normalized(a["completion" if t == "resume" else "continuation"])
            if len(suffix.split()) >= 16 and (" " + suffix + " ") in (
                " " + normalized(pre) + " "
            ):
                tags.append("long_suffix_in_context")
        if len(v) >= 16 and (" " + nb + " ") in (" " + normalized(pre) + " "):
            tags.append("long_answer_in_context")
        return dict(
            key=k,
            parent=m["id"],
            program=sha(c),
            flags=sorted(set(tags)),
            body_tokens=len(v),
            family=family(m) or m["topic"],
            statement=sha(cleanstmt(b[m["begin_byte"] : off].decode())),
            type=m["alpha_type"],
        )

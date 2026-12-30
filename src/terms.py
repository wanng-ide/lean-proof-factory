"""Content hashes on the elaborated Lean expression DAG, not on tactic strings."""

import hashlib
import json


def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()


def fingerprint(s):
    root, nodes = json.loads(s)
    alpha = []
    shape = []
    for tag, v in nodes:
        if tag == "md":
            alpha.append(alpha[v[1]])
            shape.append(shape[v[1]])
            continue
        if tag == "leaf":
            detail = v
            opaque = v if v.startswith("Lean.Expr.bvar ") else v.partition(" ")[0]
            children = []
        elif tag == "app":
            children = v
            detail = opaque = ""
        elif tag in ("lam", "forall"):
            ty, (body, bi) = v[1]
            children = [ty, body]
            detail = opaque = bi
        elif tag == "let":
            ty, (value, (body, nd)) = v[1]
            children = [ty, value, body]
            detail = opaque = str(nd)
        elif tag == "proj":
            n, (i, arg) = v
            children = [arg]
            detail = n + "/" + str(i)
            opaque = str(i)
        else:
            raise ValueError(tag)
        # Constant/literal payloads are framed separately from fixed-size child hashes.
        a = hashlib.sha256((tag + "\0" + detail + "\0").encode())
        b = hashlib.sha256((tag + "\0" + opaque + "\0").encode())
        for i in children:
            a.update(alpha[i])
            b.update(shape[i])
        alpha.append(a.digest())
        shape.append(b.digest())
    return alpha[root].hex(), shape[root].hex(), len(nodes)


def reduce_one(r):
    typ = r.pop("closed")
    val = r.pop("proof")
    if typ:
        r["alpha_type"] = fingerprint(typ)[0]
        r["alpha"], r["shape"], r["nodes"] = fingerprint(val)
        r["exact"] = sha(val)
        r["lemmas"] = sorted(set(r["lemmas"]))
    return r


def test():
    def h(s):
        return fingerprint(json.dumps([len(s) - 1, s]))

    a = [["leaf", "Lean.Expr.const \u0060True []"], ["leaf", "Lean.Expr.bvar 0"]]
    x = a + [["lam", ["x", [0, [1, "default"]]]]]
    y = a + [["lam", ["y", [0, [1, "default"]]]], ["md", ["m", 2]]]
    z = [["leaf", "Lean.Expr.const \u0060False []"]] + x[1:]
    assert h(x)[:2] == h(y)[:2] and h(x)[0] != h(z)[0] and h(x)[1] == h(z)[1]
    assert h(x)[1] != h(a + [["app", [0, 1]]])[1]


if __name__ == "__main__":
    test()

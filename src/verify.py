"""Recovery-safe independent candidate replay. Per-module isolation, bounded retries."""

from engine import *


def result(m, v, path, j):
    raw = folder("scan", m) / "raw.gz"
    require(digest(raw) == v["scan"], "scan data changed")
    log = path / ("worker%d.txt" % j)
    r = measure(
        [sys.executable, "-B", S / "worker.py", m, path, raw, str(j)],
        dict(os.environ),
        log,
        3200 if j else 920,
    )
    if r["rc"]:
        return dict(r, status="failed", error=log.read_text(errors="replace")[-650:])
    out = {
        s: digest(path / s)
        for s in (
            "rows.gz",
            "jobs.json",
            "candidates.jsonl",
            "attempts.jsonl",
            "counts.json",
        )
    }
    stats = read(path / "counts.json")
    require(stats["scanned"] == v["n"], "scan count changed")
    return dict(r, status="ok", outputs=out, **stats)


def main():
    lock = locked("verify")
    nodes = read(D / "graph.json")["nodes"]
    done = {v["module"]: v for v in rows(D / "scan.jsonl")}
    for m, v in nodes.items():
        if done[m]["status"] == "ok":
            v.update(scan=done[m]["outputs"]["raw.gz"], n=done[m]["n"])
            v["key"] = sha(v["key"] + v["scan"])

    def bad(m):
        return [] if done[m]["status"] == "ok" else [m]

    salt = sha(
        canonical(
            [digest(W / "templates.json"), digest(W / "bin/phys"), conf]
            + [
                digest(S / f)
                for f in [
                    "verify.py",
                    "worker.py",
                    "routes.py",
                    "terms.py",
                    "policy.py",
                    "lexer.py",
                    "inputs/exclusions.json",
                    "contract.py",
                ]
            ]
        )
    )
    schedule(
        "verify",
        nodes,
        result,
        int(os.getenv("WORKERS", "8")),
        False,
        salt=salt,
        external=bad,
    )


if __name__ == "__main__":
    main()

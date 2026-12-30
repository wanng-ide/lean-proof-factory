"""Read each source file through the Lean frontend with fresh state. Preserve compressed raw evidence."""

from engine import *
import gzip

EXE = W / "bin/phys"


def scan(m, v, p, j):
    src = repo / v["path"]
    require(digest(src) == v["source"], "source changed")
    q = p / "spec.json"
    save(q, [dict(path=str(src), modName=m, stopAt=v["size"], targets=[])])
    log = p / ("scan%d.txt" % j)
    env = environment()
    if j:
        env["LEAN_NUM_THREADS"] = "1"
    r = measure([EXE, q, "--scan", *conf["flags"]], env, log, 1500 if j else 720)
    errors = []
    done = 0
    n = 0
    private = 0
    h = hashlib.sha256()
    archive = p / "raw.gz"
    with (
        log.open("rb") as f,
        gzip.GzipFile(str(archive), mode="wb", compresslevel=2, mtime=0) as out,
    ):
        for line in f:
            out.write(line)
            h.update(line)
            if not line.startswith(b"B4 "):
                continue
            a = json.loads(line[3:])
            if a.get("errors"):
                errors.append(a["errors"][0][:380])
            if a.get("done"):
                done += 1
            if "target" in a:
                n += 1
                private += a["target"].startswith("_private.")
    if r["rc"] or done != 1 or errors:
        with log.open("rb") as src:
            src.seek(max(log.stat().st_size - 480, 0))
            last = src.read().decode(errors="replace")
        return dict(r, status="failed", error=str(errors[:1]) if errors else last)
    log.unlink()
    return dict(
        r,
        status="ok",
        raw=h.hexdigest(),
        n=n,
        private=private,
        outputs={"raw.gz": digest(archive)},
    )


def main():
    lock = locked("scan")
    nodes = read(D / "graph.json")["nodes"]
    done = {v["module"]: v for v in rows(D / "build.jsonl")}

    def bad(m):
        return [
            d for d in nodes[m]["imports"] if done[d]["status"] not in ("ok", "reused")
        ]

    run = sha(
        canonical(
            [
                read(W / "bin/compiled.json")["key"],
                digest(EXE),
                digest(Path(__file__)),
                conf["flags"],
            ]
        )
    )
    schedule(
        "scan",
        nodes,
        scan,
        int(os.getenv("WORKERS", "8")),
        False,
        salt=run,
        external=bad,
    )


if __name__ == "__main__":
    main()

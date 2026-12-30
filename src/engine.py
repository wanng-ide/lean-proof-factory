"""Pinned, content-addressed jobs. A receipt is the atomic commit of one module."""

import json, os, sys, subprocess, hashlib, signal, shutil, time, fcntl, re, traceback
from pathlib import Path
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
from lexer import mask
from contract import sha, canonical, require

S = Path(__file__).resolve().parent
B = Path(os.getenv("FACTORY_HOME", S.parent)).resolve()
W = B / "work"
D = B / "data"
L = B / "logs"
CACHE = W / "lib"
for loc in [W, D, L, CACHE]:
    loc.mkdir(parents=True, exist_ok=True)


def read(p):
    return json.loads(p.read_bytes())


def maybe(p):
    try:
        return read(p)
    except (ValueError, OSError):
        return {}


def atomic(p, raw):
    p.parent.mkdir(exist_ok=True, parents=True)
    t = p.with_suffix(p.suffix + ".tmp")
    if isinstance(raw, str):
        raw = raw.encode()
    t.write_bytes(raw)
    os.replace(t, p)


def save(p, d):
    atomic(p, canonical(d) + "\n")


def write(p, rows):
    atomic(p, "".join(canonical(r) + "\n" for r in rows))


def rows(p):
    with p.open("rb") as f:
        for r in f:
            yield json.loads(r)


def digest(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for z in iter(lambda: f.read(1048576), b""):
            h.update(z)
    return h.hexdigest()


conf = read(S / "profiles.json")["phys"]
repo = Path(os.environ.get("PHYS_REPO", S.parent / "upstream/physlib")).resolve()
tool = Path(
    os.environ.get(
        "LEAN_HOME",
        Path.home() / ".elan/toolchains/leanprover--lean4---v4.37.1",
    )
).resolve()
lean = tool / "bin/lean"


def git(root, *cmd):
    return subprocess.check_output(["git", "-C", str(root), *cmd]).decode().strip()


def environment():
    libs = sorted(repo.glob(".lake/packages/*/.lake/build/lib/lean"))
    return dict(
        HOME=str(W),
        LANG="en_US.UTF-8",
        PATH=str(tool / "bin") + ":/usr/bin:/bin",
        LEAN_NUM_THREADS="2",
        LEAN_SYSROOT=str(tool),
        LEAN_PATH=":".join(map(str, [CACHE, *libs, tool / "lib/lean"])),
    )


def flags(m):
    return conf["options"] + (
        ["-Dweak.linter.style.multiGoal=true"] if m.startswith("PhyslibAlpha.") else []
    )


def index():
    rev = git(repo, "rev-parse", "HEAD")
    require(rev == conf["revision"], "upstream revision")
    for f in ["lake-manifest.json", "lakefile.toml", "lean-toolchain"]:
        require(
            subprocess.check_output(["git", "-C", str(repo), "show", "HEAD:" + f])
            == (repo / f).read_bytes(),
            f,
        )
    ver = subprocess.check_output(
        [lean, "--version"], env=environment(), text=True
    ).strip()
    require(
        conf["toolchain"].lstrip("v") in ver
        and (repo / "lean-toolchain").read_text().strip().endswith(conf["toolchain"]),
        "compiler version",
    )
    packages = {
        p["name"]: p["rev"] for p in read(repo / "lake-manifest.json")["packages"]
    }
    require(packages["mathlib"] == conf["mathlib"], "mathlib revision")
    for p, r in packages.items():
        dest = repo / ".lake/packages" / p
        require(git(dest, "rev-parse", "HEAD") == r, "dependency revision " + p)
        if p != "Cli":
            require(
                (dest / ".lake/build/lib/lean").is_dir(),
                "build dependencies first " + p,
            )
    roots = set(conf["roots"])
    nodes = {}
    aux = []
    for entry in git(repo, "ls-tree", "-rz", "HEAD").strip("\0").split("\0"):
        a, f = entry.split("\t", 1)
        if not f.endswith(".lean"):
            continue
        raw = (repo / f).read_bytes()
        require(
            hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
            == a.split()[-1],
            f + " changed",
        )
        code = mask(raw.decode())
        m = f[:-5].replace("/", ".")
        imports = set(
            re.findall(
                r"(?m)^[ \t]*(?:(?:public|private|meta)[ \t]+)*import[ \t]+(?:all[ \t]+)?([^\s]+)",
                code,
            )
        )
        deps = sorted(i for i in imports if i.split(".")[0] in roots)
        n = len(re.findall(r"(?m)^[^\n]*?\b(?:lemma|theorem)\s+[\w«]", code))
        v = dict(path=f, source=sha(raw), imports=deps, headers=n, size=len(raw))
        if m.split(".")[0] not in roots:
            aux.append(v)
            continue
        nodes[m] = v
    compiler = digest(lean)
    manifest_digest = digest(repo / "lake-manifest.json")

    def visit(m, stack=()):
        require(m not in stack, "cycle " + m)
        v = nodes[m]
        if "key" not in v:
            head = [
                "lean-proof-factory-v1",
                rev,
                packages,
                conf["toolchain"],
                flags(m),
                compiler,
                manifest_digest,
            ]
            v["key"] = sha(
                canonical(
                    [
                        head,
                        m,
                        v["source"],
                        [(d, visit(d, stack + (m,))) for d in v["imports"]],
                    ]
                )
            )
        return v["key"]

    if os.getenv("MODULE"):
        selected = {}

        def include(name):
            require(name in nodes, "unknown module " + name)
            if name in selected:
                return
            selected[name] = nodes[name]
            for dep in nodes[name]["imports"]:
                include(dep)

        include(os.environ["MODULE"])
        nodes = selected
    for m in nodes:
        visit(m)
    meta = dict(
        revision=rev,
        version=ver,
        lean=compiler,
        packages=packages,
        aux=aux,
        nodes=nodes,
    )
    save(D / "graph.json", meta)
    print(
        "inventory",
        len(nodes),
        "aux",
        len(aux),
        "headers",
        sum(x["headers"] for x in nodes.values()),
        flush=True,
    )
    return nodes


RSS_INTERVAL = 7


def measure(cmd, env, out, timeout, cwd=S):
    start = time.monotonic()
    expired = False
    oversize = False
    sample = start + RSS_INTERVAL
    with out.open("wb") as f:
        p = subprocess.Popen(
            cmd,
            env=env,
            stdout=f,
            stderr=subprocess.STDOUT,
            start_new_session=True,
            cwd=cwd,
        )
        while True:
            pid, status, u = os.wait4(p.pid, os.WNOHANG)
            if pid:
                break
            if not expired and time.monotonic() > sample:
                sample = time.monotonic() + RSS_INTERVAL
                try:
                    ps = subprocess.run(
                        ["ps", "-o", "rss=", "-p", str(p.pid)],
                        capture_output=True,
                        text=True,
                        timeout=2,
                    )
                    rss = ps.stdout.strip()
                    if ps.returncode or not rss.isdigit():
                        raise OSError("RSS unavailable")
                    oversize = int(rss) > 7 * 1048576
                except (OSError, subprocess.TimeoutExpired) as exc:
                    # A sandbox can reject ps. Never lose the child or its deadline.
                    print(
                        "RSS unavailable:",
                        type(exc).__name__,
                        "pid",
                        p.pid,
                        "deadline still enforced",
                        file=sys.stderr,
                        flush=True,
                    )
                    sample = float("inf")
            if not expired and (oversize or time.monotonic() - start > timeout):
                expired = True
                try:
                    os.killpg(p.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            time.sleep(0.12)
        p.returncode = os.waitstatus_to_exitcode(status)
    return dict(
        rc=p.returncode,
        timeout=expired and not oversize,
        oversize=oversize,
        cpu=round(u.ru_utime + u.ru_stime, 4),
        wall=round(time.monotonic() - start, 3),
        rss=round(u.ru_maxrss / (1048576 if sys.platform == "darwin" else 1024), 2),
    )


def folder(stage, m):
    return W / stage / m


def valid(d, key, base):
    return (
        d.get("key") == key
        and d.get("status") in ("ok", "reused")
        and d.get("outputs")
        and all(
            (base / n).is_file() and digest(base / n) == h
            for n, h in d["outputs"].items()
        )
    )


def build(m, v, path, attempt):
    f = repo / v["path"]
    dest = CACHE / Path(v["path"]).with_suffix(".olean")
    dest.parent.mkdir(exist_ok=True, parents=True)
    require(digest(f) == v["source"], "source changed")
    log = path / ("try%d.log" % attempt)
    d = measure(
        [
            lean,
            "-j" + str(1 if attempt else 2),
            "-M6144",
            *flags(m),
            "-R",
            repo,
            "-o",
            dest,
            f,
        ],
        environment(),
        log,
        1200 if attempt else 550,
    )
    if not d["rc"] and dest.is_file() and dest.with_suffix(".ir.sig").is_file():
        out = {
            str(p.relative_to(CACHE)): digest(p)
            for p in dest.parent.glob(dest.stem + ".*")
            if p.suffix in [".olean", ".private", ".server", ".ir", ".sig"]
        }
        return dict(d, status="ok", outputs=out)
    return dict(d, status="failed", error=log.read_text(errors="replace")[-900:])


def capacity(workers):
    n = min(
        workers,
        max(1, int((W / "workers").read_text()))
        if (W / "workers").exists()
        else workers,
    )
    if shutil.disk_usage(W).free < 4 * 1024**3:
        return 0
    if sys.platform == "darwin":
        s = subprocess.check_output(["vm_stat"], text=True)
        t = int(re.search(r"page size of (\d+)", s)[1])
        g = int(re.search(r"Pages occupied by compressor:\s+(\d+)", s)[1]) * t / 2**30
        if g > 8:
            return 1
        if g > 5:
            return min(3, n)
    return n


def schedule(
    stage, nodes, action, workers, prereqs=True, base=None, salt="", external=None
):
    order = {}
    children = defaultdict(list)
    r = {}
    pending = set(nodes)
    tasks = {}
    start = time.monotonic()
    deps = {m: v["imports"] if prereqs else [] for m, v in nodes.items()}
    for m in deps:
        for d in deps[m]:
            children[d].append(m)

    def rank(m):
        if m not in order:
            order[m] = 1 + max([rank(d) for d in children[m]] or [0])
        return order[m]

    names = sorted(
        nodes, key=lambda m: (-rank(m), -len(children[m]), -nodes[m]["size"], m)
    )
    keys = {
        m: sha(canonical([salt, v["key"]])) if salt else v["key"]
        for m, v in nodes.items()
    }
    dispatch = L / (stage + "-attempts.jsonl")
    begin = time.time()

    def do(m):
        p = folder(stage, m)
        p.mkdir(exist_ok=True, parents=True)
        with (p / "job.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            d = maybe(p / "done.json")
            if valid(d, keys[m], base or p):
                return dict(d, hit=True)
            for j in range(2):
                try:
                    d = action(m, nodes[m], p, j)
                except Exception:
                    d = dict(status="failed", error=traceback.format_exc()[-900:])
                d.update(module=m, key=keys[m], attempt=j, at=time.time())
                with dispatch.open("a") as fd:
                    fd.write(
                        canonical({k: v for k, v in d.items() if k != "outputs"}) + "\n"
                    )
                if d["status"] != "failed":
                    break
            save(p / "done.json", d)
            return d

    def update():
        obj = dict(
            stage=stage,
            start=begin,
            time=time.time(),
            total=len(nodes),
            done=len(r),
            hits=sum(bool(t.get("hit")) for t in r.values()),
            status=Counter(t["status"] for t in r.values()),
            running=list(tasks.values()),
            wall=round(time.monotonic() - start, 2),
        )
        save(W / (stage + "-status.json"), obj)
        return obj

    check_at = 0
    limit = workers
    with ThreadPoolExecutor(workers) as pool:
        while pending or tasks:
            if time.monotonic() >= check_at:
                limit = capacity(workers)
                check_at = time.monotonic() + 4
            if (W / "pause").exists() or not limit:
                if not tasks:
                    print("paused", update(), flush=True)
                    raise SystemExit(75)
            else:
                for m in names:
                    if len(tasks) >= limit:
                        break
                    if m not in pending:
                        continue
                    if not all(d in r for d in deps[m]):
                        continue
                    bad = [
                        d for d in deps[m] if r[d]["status"] in ("failed", "blocked")
                    ]
                    if external is not None:
                        bad += external(m)
                    pending.remove(m)
                    if bad:
                        r[m] = dict(status="blocked", module=m, deps=bad, key=keys[m])
                        continue
                    tasks[pool.submit(do, m)] = m
            if not tasks:
                if pending and not (W / "pause").exists() and limit:
                    continue
                continue
            for fut in wait(tasks, timeout=3, return_when=FIRST_COMPLETED).done:
                m = tasks.pop(fut)
                d = fut.result()
                r[m] = d
                print(
                    stage,
                    len(r),
                    len(nodes),
                    m,
                    d["status"],
                    str(d.get("error", ""))[-150:],
                    flush=True,
                )
            update()
    write(D / (stage + ".jsonl"), [r[m] for m in sorted(r)])
    print("summary", update(), flush=True)
    return r


def locked(stage):
    f = (W / (stage + ".lock")).open("a")
    fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    return f


if __name__ == "__main__":
    lock = locked("build")
    schedule("build", index(), build, int(os.getenv("WORKERS", "8")), base=CACHE)

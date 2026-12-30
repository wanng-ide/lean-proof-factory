"""Supervisor and tmux launcher. Resume is the default."""

from engine import *
import shlex


def launch():
    name = os.getenv("SESSION", "physlib")
    require(re.fullmatch("[A-Za-z0-9_-]+", name), "session")
    require(shutil.which("tmux"), "Install tmux first, or use bash run.sh run")
    exports = {
        k: v
        for k, v in os.environ.items()
        if k
        in {
            "PHYS_REPO",
            "LEAN_HOME",
            "WORKERS",
            "FACTORY_HOME",
            "PATH",
            "MODULE",
            "SESSION",
        }
    }
    prefix = ["env", *[k + "=" + v for k, v in exports.items()]]
    if sys.platform == "darwin":
        prefix += ["caffeinate", "-i"]
    cmd = (
        shlex.join(prefix + ["bash", str(S.parent / "run.sh"), "run"])
        + " 2>&1 | tee -a "
        + shlex.quote(str(L / "controller.txt"))
    )
    subprocess.run(
        [
            "tmux",
            "-L",
            "proof-factory",
            "new-session",
            "-d",
            "-s",
            name,
            "-c",
            str(S.parent),
            cmd,
        ],
        check=True,
    )
    print("tmux -L proof-factory attach -t", name)


def status():
    info = maybe(W / "state.json")
    if not info:
        print("尚未启动。运行 bash run.sh start")
        return
    st = info["status"]
    if st == "running":
        try:
            os.kill(info["pid"], 0)
        except ProcessLookupError:
            st = "interrupted"
    print(
        "阶段",
        info["stage"],
        "状态",
        st,
        "进程",
        info["pid"],
        "开始",
        time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(info["began"])),
    )
    if (W / "pause").exists():
        print("已请求暂停，等待在途作业结束")
    for k, title in [("build", "编译"), ("scan", "提取"), ("verify", "重验")]:
        d = maybe(W / (k + "-status.json"))
        if not d:
            continue
        pct = round(100 * d["done"] / d["total"], 1)
        print(
            f"{title} {d['done']}/{d['total']} ({pct}%)  命中 {d['hits']}  在途 {len(d['running'])}  失败 {d['status'].get('failed', 0)}  受阻 {d['status'].get('blocked', 0)}  本次耗时 {round(d['wall'])} 秒"
        )
        if k == info["stage"] and d["running"]:
            print("运行中", ", ".join(str(n) for n in d["running"][:3]))
    for k in ("scan", "verify"):
        records = [
            r
            for p in (W / k).glob("*/done.json")
            if (r := maybe(p)).get("status") == "ok"
        ]
        if not records:
            continue
        if k == "scan":
            print("解析到的声明", sum(a["n"] for a in records))
        else:
            print(
                "全局去重前父题",
                sum(a["parents"] for a in records),
                "示范",
                sum(a["records"] for a in records),
            )
    print("可用磁盘", round(shutil.disk_usage(W).free / 2**30, 1), "GiB")
    if (D / "summary.json").exists():
        s = read(D / "summary.json")
        print("整库", canonical(s["total"]))
        print("增量", canonical(s["delta"]))
        if info["stage"] == "audit" and st == "done":
            print("验收通过，产物目录", B / "sft")


def run():
    lock = locked("control")
    require(1 <= int(os.getenv("WORKERS", "8")) <= 32, "WORKERS must be in [1,32]")
    (W / "pause").unlink(missing_ok=True)
    began = time.time()
    for code, stage in [
        ("engine", "build"),
        ("compiler", "compile"),
        ("scan", "scan"),
        ("verify", "verify"),
        ("export", "export"),
        ("review", "audit"),
    ]:
        start = time.time()
        item = dict(
            stage=stage, began=began, start=start, pid=os.getpid(), status="running"
        )
        save(W / "state.json", item)
        print(time.ctime(), stage, flush=True)
        path = L / (stage + ".txt")
        with path.open("ab") as f:
            p = subprocess.Popen(
                [sys.executable, "-u", "-B", str(S / (code + ".py"))],
                stdout=f,
                stderr=subprocess.STDOUT,
                cwd=S,
            )
            _, rc, u = os.wait4(p.pid, 0)
            p.returncode = os.waitstatus_to_exitcode(rc)
        item.update(
            end=time.time(),
            rc=p.returncode,
            cpu=u.ru_utime + u.ru_stime,
            rss=u.ru_maxrss,
            wall=time.time() - start,
            status="paused"
            if p.returncode == 75
            else "error"
            if p.returncode
            else "done",
        )
        with (L / "stages.jsonl").open("a") as f:
            f.write(canonical(item) + "\n")
        save(W / "state.json", item)
        if p.returncode:
            raise SystemExit(p.returncode)
    print(time.ctime(), "complete")


if __name__ == "__main__":
    {"run": run, "status": status, "start": launch}[sys.argv[1]]()

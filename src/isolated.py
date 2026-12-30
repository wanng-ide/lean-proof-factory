"""Compile configured checkers locally and recheck the increment. No history, no installed Python modules."""

from pathlib import Path
import subprocess, os, json, time, resource, concurrent.futures, sys
from collections import defaultdict
from contract import parse, assemble, require, sha, canonical
from terms import reduce_one

AX = {"propext", "Classical.choice", "Quot.sound"}
W = Path("run")
PROFILES = json.loads(Path("profiles.json").read_text())


def module_aware(k):
    return PROFILES[k]["adapter"] == "CheckModule"


def config(runtime, k):
    d = (runtime / k).resolve()
    conf = json.loads((d / "config.json").read_text())
    require(conf["toolchain"] == PROFILES[k]["toolchain"], k + " version")
    root = d / "toolchain"
    env = dict(
        HOME=str(W.resolve()),
        PATH=str(root / "bin") + ":/usr/bin:/bin",
        LEAN_SYSROOT=str(root),
        LEAN_PATH=":".join(str(d / x) for x in conf["lib"] + [str(root / "lib/lean")]),
        LEAN_NUM_THREADS="2",
        LANG="en_US.UTF-8",
    )
    version = subprocess.check_output(["lean", "--version"], env=env, text=True)
    require(conf["toolchain"].lstrip("v") in version, version)
    return env


def compile_checker(k, e, harvest=False):
    base = Path("CheckModule.lean" if module_aware(k) else "Check.lean").read_text()
    base = base.replace(
        'if md.startsWith "OAI."',
        'if md.startsWith "FLT." || md.startsWith "ConNF." || md.startsWith "OAI."',
    )
    base = base.replace(
        "def report (", Path("guard.lean").read_text() + "\ndef report ("
    )
    base = base.replace(
        'if kind == "reference" then stateDump id st atVal',
        'if kind.startsWith "D" then guard46 kind st',
    )
    base = base.replace(
        '(if kind == "bridge" then "bridge_fact" else "hstep")', '"p2_bridge"'
    )
    if harvest:
        base = base.replace(
            "def report (", Path("harvest.lean").read_text() + "\ndef report ("
        )
        base = base.replace(
            'if kind.startsWith "D" then guard46 kind st',
            """if kind.startsWith "D" then guard46 kind st
      if kind.startsWith "P" then hints44 kind orig st key
      if kind.startsWith "U" then trace45 kind st atVal stop
      if kind == "source" then
        let code := key.toString
        hints44 code orig st key
        trace45 code st atVal stop
        trace46 code st atVal stop
        collect48 code st atVal stop""",
        )
    # Verify hasSorry independently. The complete axiom set (including imported
    # ranges and the separately proven private dependency) is checked in Python.
    if module_aware(k):
        restrict = next(
            t for t in base.splitlines() if "ok := !th.value.hasSorry && axs.all" in t
        )
        base = base.replace(restrict, "      ok := !th.value.hasSorry")
    target = str(W / k)
    if sys.platform.startswith("linux"):
        # The internal timer is informational. wait4 measures actual child CPU on both hosts.
        hook = '@[extern "batch_cpu_us"] opaque cpuMicros : IO UInt64'
        require(hook in base, "timer")
        Path(target + ".lean").write_text(
            base.replace(
                hook,
                "def cpuMicros : IO UInt64 := do return ((← IO.monoNanosNow) / 1000).toUInt64",
            )
        )
        env = e.copy()
        env.pop("LEAN_PATH", None)
        for cmd in (
            ["lean", "-R", str(W.resolve()), "-c", target + ".c", target + ".lean"],
            [
                "leanc",
                "-leanshared",
                "-O1",
                "-Wl,--no-as-needed",
                "-Wl,-rpath," + e["LEAN_SYSROOT"] + "/lib/lean",
                "-o",
                target,
                target + ".c",
                "-lleanshared",
                "-lInit_shared",
            ],
        ):
            subprocess.run(cmd, env=env, check=True, timeout=600)
        return
    Path(target + ".lean").write_text(base)
    bare = e.copy()
    bare.pop("LEAN_PATH")
    for cmd in [
        ["lean", "-R", str(W.resolve()), "-c", target + ".c", target + ".lean"],
        [
            "/usr/bin/cc",
            "-O2",
            "-I" + e["LEAN_SYSROOT"] + "/include",
            "-c",
            "cpu.c",
            "-o",
            target + ".o",
        ],
        [
            "leanc",
            "-leanshared",
            "-Wl,-rpath," + e["LEAN_SYSROOT"] + "/lib/lean",
            "-O2",
            "-o",
            target,
            target + ".c",
            target + ".o",
        ],
    ]:
        subprocess.run(cmd, env=bare, check=True, timeout=180)

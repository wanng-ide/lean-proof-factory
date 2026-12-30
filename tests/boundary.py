"""Repository allowlist. Tracked data, hidden evaluation inputs and binary archives fail CI."""

import hashlib, json, subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[1]
names = (
    subprocess.check_output(["git", "-C", root, "ls-files", "-z"]).decode().split("\0")
)
for n in filter(None, names):
    p = root / n
    if p.is_symlink() or p.stat().st_size > 300000:
        raise ValueError(n)
    if n in {
        ".gitignore",
        "run.sh",
        ".github/workflows/ci.yml",
        "LICENSE",
        "NOTICE",
        "CITATION.cff",
    }:
        continue
    if p.suffix == ".md" and (p.parent == root or p.parent == root / "docs"):
        continue
    if p.parent == root / "docs/figures" and p.name in {
        "stats.json",
        "pipeline.png",
        "pipeline-zh.png",
        "production.json",
        "overview.png",
        "overview-zh.png",
        "length.png",
        "length-zh.png",
        "coverage.png",
        "coverage-zh.png",
    }:
        continue
    if p.parent == root / "src" and (
        p.suffix in {".lean", ".py", ".c"} or p.name == "profiles.json"
    ):
        continue
    if p.parent == root / "tests" and p.suffix == ".py":
        continue
    if p.parent == root / "src/inputs" and p.name in {
        "attributes",
        "baseline.json",
        "exclusions.json",
        "instructions.json",
        "lock.json",
        "public-hold.json",
    }:
        continue
    raise ValueError("unexpected file " + n)
d = root / "src/inputs"
for k in ("baseline.json", "exclusions.json"):
    if any(json.loads((d / k).read_bytes()).values()):
        raise ValueError("internal filters in " + k)
for k, h in json.loads((d / "lock.json").read_bytes()).items():
    if hashlib.sha256((d / k).read_bytes()).hexdigest() != h:
        raise ValueError("input changed " + k)
print("Code/data boundary and locked input digests OK")

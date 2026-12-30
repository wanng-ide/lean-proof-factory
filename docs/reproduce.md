# Reproduction guide

## 1. Establish the trust boundary

Use a disposable macOS or Linux environment with a POSIX shell, Git, Python 3.9+, a C compiler and the official Lean toolchain. Background execution also needs tmux. Review the checkout before running Lake, Lean or any build script. Keep unrelated credentials out of the worker environment. The Python worker limits resource use but is not a security sandbox.

The first profile fixes Physlib revision `272362610c71f9f131cfb2fa6ab7fc03364dd355`, Lean `v4.37.1` and Mathlib revision `58f6e1abecd1dd1ec62c854c5c1d0aa266502bcf`. Use the same pinned `lake-manifest.json`. With elan available, an example setup is

```bash
mkdir -p upstream
git clone https://github.com/leanprover-community/physlib.git upstream/physlib
export PHYS_REPO="$PWD/upstream/physlib"
git -C "$PHYS_REPO" checkout --detach 272362610c71f9f131cfb2fa6ab7fc03364dd355
elan toolchain install leanprover/lean4:v4.37.1
export LEAN_HOME="$(cd "$PHYS_REPO" && lean --print-prefix)"
(cd "$PHYS_REPO" && lake exe cache get)
```

If an upstream binary cache is unavailable, build the locked dependencies with Lake in the checkout. The factory verifies the checkout, tracked Lean file bytes, compiler version, manifest and dependency Git revisions. It requires compiled dependencies under `.lake/packages`. It does not download tools or precompiled libraries on its own. The tagged runtime has been exercised locally with those dependencies prebuilt. A zero-cache build of the whole upstream and hosted CI are separate release checks.

## 2. Reproduce one module or its dependency closure

```bash
export FACTORY_HOME="$PWD/out/neutrino"
export MODULE=Physlib.Particles.NeutrinoPhysics.Basic
export WORKERS=1
bash run.sh run
bash run.sh verify
```

The selector follows ordinary explicit imports inside the profile. A missing module fails early. Use separate output directories when changing the module selection, toolchain or source. Run the same command again to resume after interruption. Modules with valid receipts and matching output hashes can be reused. Replace a corrupted output by rerunning the stage, without editing evidence.

With the companion snapshot available, run `python3 -B src/dataset.py check "$SNAPSHOT"` and then `python3 -B src/compare.py "$SNAPSHOT" "$FACTORY_HOME" "$MODULE"`. The comparison checks the snapshot's index against locally accepted IDs and compares program, source, target, type, proof and shape digests. It must find every sample selected for the snapshot. A local run may contain additional samples because the public policy tables are empty.

## 3. Run the pinned library

```bash
unset MODULE
export FACTORY_HOME="$PWD/out/physlib"
export WORKERS=4
bash run.sh start
bash run.sh status
# Optional background controls
# bash run.sh pause
# bash run.sh start
# tmux -L proof-factory attach -t physlib
```

Use `bash run.sh run` in a foreground shell. A pause drains current work. On restart use the same variables and output path. Observe `logs/stages.jsonl`, `work/state.json` and `data/failures.jsonl`. Check module coverage in `data/summary.json` before accepting a run. A valid partial export can coexist with failed modules.

## 4. Export a review candidate

After a successful local audit, choose two unused paths. Both commands below leave existing snapshots untouched.

```bash
python3 -B src/dataset.py build "$FACTORY_HOME" "$PWD/out/rendered"
python3 -B src/curate.py "$PWD/out/rendered" "$PWD/out/review"
python3 -B src/dataset.py check "$PWD/out/review"
# Full-library runs only, with examples in all three roots
python3 -B src/subsets.py "$PWD/out/review" "$PWD/out/by-source"
python3 -B src/dataset.py check "$PWD/out/by-source"
```

The local `sft` and `delta` directories are overlapping views. With an empty historical baseline they coincide. Never concatenate them. `build` re-renders original instructions and checks that each Lean program is byte-identical to the accepted program. `curate` removes held file paths and `plan` samples whose explicit signature modules are held. It does not check all transitive dependencies or authorize publication. Do not release a fresh run until evaluation overlap, source attribution, licenses and candidate files have been reviewed.

The release bundle additionally includes a dataset card, upstream license texts, modification notice and file checksums. A fresh run does not generate legal notices or confer rights. The exact internal exclusion list, research logs and held-out split are intentionally absent.

## Troubleshooting

| Symptom | Action |
|---|---|
| Revision or dependency mismatch | Restore the pinned tree, manifest and compatible dependency build. Use a new output directory. |
| Missing module | Check the root against `src/profiles.json` and inspect dependency compilation logs. |
| Memory pressure | Start with one worker and keep adequate free disk space. |
| Zero or partial output | Inspect `logs/verify.txt`, `data/failures.jsonl` and stage summaries. Do not count skipped modules as passes. |
| Timeline differences | Compare toolchain, local environment and dependency cache. CPU seconds and wall time differ. |

## 5. Reproduce the figures

From the code root, set `SNAPSHOT` to the unpacked dataset. The first command checks the file hashes, pairs the training samples with the provenance records, and counts parent coverage. Rendering requires Pillow 10+ and suitable Latin and Chinese fonts. Set `PLOT_FONT`, `PLOT_BOLD` and `PLOT_CJK` to local font paths if needed.

```bash
python3 -B src/statistics_release.py "$SNAPSHOT" docs/figures/stats.json
python3 -B src/plot_release.py
python3 -B src/plot_pipeline.py
```

Each task’s share is its sample count divided by the total number of training samples. Coverage within a subset uses the number of distinct source theorems in that subset. For the length figure the grouping variable is the exact UTF-8 byte length of the decoded whole proof, including indentation. Percentiles use the nearest-rank method. A continuation or bridge counts once per parent.

The process diagram uses [production.json](figures/production.json), a frozen aggregate from the v0.1.0 run. Attempt counts include multiple candidates per task. Passed candidates satisfy both Lean and task-specific checks. Selected counts include at most one per theorem and task. The later stages remove duplicate source theorems and withhold sources outside the reviewed scope. The final snapshot cannot reconstruct discarded attempts.

To check how answers were derived, join each index entry to the `whole` entry with the same `parent` and compare `program`, `proof` and `shape`. Recompute each `program` via `contract.assemble` and compare against the pinned source through that declaration to check byte identity. This comparison concerns Lean code only. It excludes prompts and message formatting.

# Lean Proof Factory · 75K Training Examples

Build proof-training data from a Lean 4 library. The factory captures real proof states, creates five tasks per theorem when possible, and checks the reconstructed answers in Lean.

[中文](README.zh-CN.md) · [Dataset on Hugging Face](https://huggingface.co/datasets/wanng/Lean-Proof-Corpus) · [Reproduction guide](docs/reproduce.md) · [Verification](docs/method.md) · [Licensing](LICENSING.md)

**Junjie Wang** (PIN Team) · **Yuhan Sun** (PIN Team)

**v0.1.0 · [Lean-Proof-Corpus](https://huggingface.co/datasets/wanng/Lean-Proof-Corpus)** · 75,116 examples from 18,279 theorems · 3 subsets

Use Python alone to read the corpus. Generating new examples takes Python 3.9+, Lean 4.37.1 and a pinned Physlib checkout. No model, GPU or API key is required.

> The original code and documentation are licensed under **[Apache-2.0](LICENSE)**. **Follow the licenses of the source repositories and individual files** when using examples or generating and redistributing data. Retain applicable attribution and modification notices. See [upstream terms](LICENSING.md).

## One theorem, five tasks

When all three phases are zero, the diagonal phase matrix is the identity. The [Physlib proof by Prabhoda Chandra Sarjapur](https://github.com/leanprover-community/physlib/blob/272362610c71f9f131cfb2fa6ab7fc03364dd355/Physlib/Particles/NeutrinoPhysics/Basic.lean#L31-L34) compares two arbitrary entries, then simplifies. This excerpt omits imports and the definition of `diagPhase`.

```lean
lemma diagPhase_zero:
    diagPhase (fun _ : Fin 3 => 0) = 1 := by
    ext i j
    simp [Matrix.one_apply]
```

For **`resume`**, stop after `ext i j`. Lean reports the following goal.

```text
i j : Fin 3
⊢ diagPhase (fun x => 0) i j = 1 i j
```

The model only needs to produce the remaining line. Here is the exact answer payload after the empty reasoning delimiter. The four spaces belong to the answer.

```json
{
  "completion": "    simp [Matrix.one_apply]"
}
```

| Task | Input for this theorem | Supervised answer | Rows |
|---|---|---|---:|
| `whole` | Declaration ending in `?PROOF` | Complete Lean term starting with `by` | 18,279 |
| `plan` | Declaration and four signatures, including `Matrix.ext` | A full proof in `proof` | 18,156 |
| `resume` | Prefix through `ext i j` and the resulting goal | Only the suffix in `completion` | 11,063 |
| `discover` | Original matrix equality | A proposition about entries, its proof and a continuation that uses it | 9,342 |
| `repair` | A failing `constructor` and Lean’s first error | The entire corrected proof in `proof` | 18,276 |

The four rows for `whole`, `plan`, `resume` and `repair` reconstruct the same Lean program. The `discover` row introduces `p2_bridge` and reconstructs a second program. This one theorem contributes **five training examples and two distinct programs**.

<details>
<summary>See the intermediate proposition and its use in the actual discover answer</summary>

```json
{
  "proposition": "∀ (i j : Fin (3 : ℕ)), diagPhase (fun (x : Fin (3 : ℕ)) => (0 : ℝ)) i j = (1 : Matrix (Fin (3 : ℕ)) (Fin (3 : ℕ)) ℂ) i j",
  "proof": "by\n      intro i j\n      simp [Matrix.one_apply]",
  "continuation": "\n    ext i j\n    exact p2_bridge i j"
}
```

The generator inserts `have p2_bridge` and checks the complete program. The continuation calls `p2_bridge i j` to close each entrywise equality.

</details>

[Inspect all five original chat records](https://huggingface.co/datasets/wanng/Lean-Proof-Corpus/blob/main/examples/diagPhase_zero.json) · [Source attribution and modifications](NOTICE)

## How the corpus is built

![Production stages from Lean source to the curated corpus](docs/figures/pipeline.png)

**Where do the answers come from?** Lean parses the source, records proof states and checks answers. Python uses those observations to construct tasks. The v0.1.0 run used no teacher-generated answers.

- **65,774 examples** reconstruct the upstream Lean program byte for byte. This includes `whole`, `plan`, `resume` and `repair`. In a repair example the input is intentionally broken. Its target restores the original proof.
- **9,342 examples** use `discover`. Rules extract or construct an intermediate proposition from the original proof, insert a checked `have` and use it to finish the theorem. Compared with the corresponding `whole` records, 5,939 proof-term fingerprints and 5,909 structural fingerprints change. These figures measure differences in representation, not independent mathematical solutions.

The five boxes count **candidates before verification**. Of 122,949 attempts, 102,423 passed Lean and task checks. Only one answer per parent and task could be selected. Deduplication left 76,790 rows, of which 1,674 were withheld during source review.

[Counts at each stage](docs/figures/production.json) · [Reproduce the diagram](docs/reproduce.md#5-reproduce-the-figures)

## What is in v0.1.0?

![Examples by task and source subset](docs/figures/overview.png)

| Subset | Training rows | Parents | All five tasks |
|---|---:|---:|---:|
| `Physlib` | 28,353 | 7,014 | 2,459 |
| `PhyslibAlpha` | 41,332 | 9,895 | 4,359 |
| `QuantumInfo` | 5,431 | 1,370 | 480 |
| **All subsets** | **75,116** | **18,279** | **7,298** |

The three subsets are library roots in one pinned upstream repository. Each has a `train` split. The corpus contains 27,621 distinct assembled programs, 24,208 Lean proof fingerprints and 22,299 structural fingerprints. These fingerprints measure different kinds of duplication. They cannot count mathematically independent solutions.

**7,298 theorems have all five tasks.** Of 864 whole answers longer than 1,024 UTF-8 bytes, 857 have a continuation and 750 have a bridge. These counts measure supervision coverage. Training gains require separate experiments.

[Subset coverage](docs/figures/coverage.png) · [Coverage by proof length](docs/figures/length.png) · [Chart data](docs/figures/stats.json) · [Recompute](docs/reproduce.md#5-reproduce-the-figures)

## Inspect a local snapshot

Run these commands from the code root. The standard-library reader never executes the Lean text inside a dataset. Set `SNAPSHOT` to a local copy of the separate dataset.

```bash
export SNAPSHOT=/absolute/path/to/Lean-Proof-Corpus
python3 -B src/dataset.py show "$SNAPSHOT" diagPhase_zero
python3 -B src/dataset.py check "$SNAPSHOT"
```

`check` reads all three training files and their matching indexes, checks their hashes against the manifest, decodes the five task formats and recomputes IDs, program digests and summary counts. It checks the recorded evidence. It does not invoke Lean. Verify the expected release digest independently before relying on the snapshot.

### Generate with Lean

Prepare the [pinned dependencies](docs/reproduce.md) and set `PHYS_REPO` and `LEAN_HOME`. Use only trusted sources. Lean projects can execute code at build time.

```bash
export MODULE=Physlib.Particles.NeutrinoPhysics.Basic
export FACTORY_HOME="$PWD/out/neutrino"
export WORKERS=1
bash run.sh run
bash run.sh verify
python3 -B src/compare.py "$SNAPSHOT" "$FACTORY_HOME" "$MODULE"
```

In the local acceptance run this module produced 33 examples. All 30 rows retained in the corpus matched the fresh Lean run. Three extra rows were intentionally filtered from the release by the private evaluation-overlap policy. Only empty policy inputs ship in this repository. A new local run is a source of candidates, not a byte-identical reconstruction of the curated release.

For full production use a **fresh output directory**, unset `MODULE` and run `bash run.sh start`. Use `bash run.sh status`, `bash run.sh pause` or `bash run.sh resume` with the same environment. Background execution requires tmux. Use `bash run.sh run` for foreground execution. The default profile is restricted to the three Physlib library roots.

## How verification works

The generator restores the environment immediately before the declaration and checks the assembled proof with Lean. It checks the target type and allowed axioms, rejects holes and records proof fingerprints. For `resume` it also matches the intermediate goal. For `repair` the first error must recur. For `discover` the intermediate statement must be checked and used.

The code includes deterministic generation, the Lean checker, bounded retries, local checkpoints, overlap filter interfaces and a file-based teacher interface. No teacher is called. The initial profile does not reproduce the internal multi-host scheduler or other upstream adapters.

## Development

```bash
PYTHONPATH=src FACTORY_HOME="$(mktemp -d)" python3 -B -m unittest discover -s tests -v
# In a Git checkout
python3 -B tests/boundary.py
```

[Contribution guide](CONTRIBUTING.md) · [Security](SECURITY.md) · [Release notes](CHANGELOG.md). Inspired by the public format of [Riemann-8K-SFT](https://huggingface.co/datasets/WaltonFuture/Riemann-8K-SFT/tree/847019cf6c9fa077fb42225fb71547b48bc4b92c). This project uses original instructions and an independently developed generation pipeline.

## Citation

For both the code and data, please cite the GitHub repository [wanng-ide/lean-proof-factory](https://github.com/wanng-ide/lean-proof-factory).

Junjie Wang and Yuhan Sun. *Lean Proof Factory*, v0.1.0. PIN Team. GitHub.

```bibtex
@software{wang_sun_lean_proof_factory,
  author       = {Wang, Junjie and Sun, Yuhan},
  title        = {Lean Proof Factory},
  organization = {PIN Team},
  version      = {v0.1.0},
  publisher    = {GitHub},
  url          = {https://github.com/wanng-ide/lean-proof-factory}
}
```

# Lean Proof Factory · 716K Training Samples

[简体中文](README.zh-CN.md) · [Hugging Face](https://huggingface.co/datasets/pin-team/Lean-Proof-Corpus/tree/v0.2.0) · [Examples](https://huggingface.co/datasets/pin-team/Lean-Proof-Corpus/blob/v0.2.0/examples/README.md) · [Verification](docs/corpus.md) · [Reproduction](docs/reproduce.md)

**v0.2.0** · Junjie Wang, Baorong Shi, and Yuhan Sun · PIN Team

Lean Proof Factory turns Lean 4 proofs into five kinds of training tasks. Python constructs the prompts and answers. Lean checks the reconstructed proofs in their original context. The [v0.2.0 corpus](https://huggingface.co/datasets/pin-team/Lean-Proof-Corpus/tree/v0.2.0) contains **716,360 samples** from **180,348 theorems** across **13 subsets**.

| Goal | Where to start | Requirements |
|---|---|---|
| Read a training example | [Stream a subset](https://huggingface.co/datasets/pin-team/Lean-Proof-Corpus/tree/v0.2.0) or [inspect five conversations](https://huggingface.co/datasets/pin-team/Lean-Proof-Corpus/blob/v0.2.0/examples/zero_mem_projectiveCone.jsonl) | Browser or Python with `datasets` |
| Verify all 13 subsets | [Check a downloaded snapshot](docs/corpus.md) | Python 3.9+ with its standard library |
| Generate new tasks | [Run the pinned Physlib profile](docs/reproduce.md) | Python, Lean 4.37.1 and compiled dependencies |

The public generator supports the pinned Physlib checkout. The scheduler used to produce the other subsets is not included in this release.

## 1. From source proof to verified sample

We generated the tasks with Python rules and Lean 4, without a teacher model or a generation API. This describes how we built the dataset. Upstream authors may have used different tools.

![Five task branches, Lean replay and selection from 728,238 verified inputs to 716,360 released samples](docs/figures/pipeline.png)

**What Lean checks.** We reconstruct the entire declaration in the environment immediately before the theorem. Lean checks the type and closes the goals. We inspect the axioms, match the state at a continuation point, reproduce the first error for a repair, and check that a bridge lemma appears in the rest of the proof.

**What the counts mean.** The five branches show verified samples **entering the merge**. Of 728,238 inputs, we excluded 11,350 for copyable answers or provenance concerns, 498 that lost their associated full proof, and 30 in conflicts across machines. That left **716,360 samples (98.37%)**. This percentage measures retention during the merge. See the [screening counts](docs/figures/production.json) and [final task totals](docs/figures/stats.json).

## 2. One theorem, five tasks

Why does a projective cone contain the zero vector? The [definition](https://github.com/openai/math/blob/25d68c071b4859f800ddbe07a3d51f37830104d2/lean/OAI/AlgebraicGeometry/ComplexGroups/HolomorphicAlgebraicity/ProjectiveCone.lean) only imposes a condition on nonzero vectors. At zero, `intro h` gives `h : 0 ≠ 0`. Applying `h` to `rfl` proves `False`, which closes the goal. Here is the proof from the original module.

```lean
theorem zero_mem_projectiveCone (Z : Set (Projectivization ℂ (ι → ℂ))) :
    (0 : ι → ℂ) ∈ projectiveCone Z := by
  intro h
  exact False.elim (h rfl)
```

| Task | Input for this theorem | What the model returns | Released samples |
|---|---|---|---:|
| `whole` | The declaration ending in `?PROOF` | The full Lean proof starting with `by` | 180,348 |
| `plan` | The declaration and the signature of `rfl` | The full proof in `proof` | 178,682 |
| `resume` | The proof through `intro h` and the current goal | `exact False.elim (h rfl)` in `completion` | 86,427 |
| `repair` | The failed `assumption` step and Lean’s first diagnostic | The full corrected proof in `proof` | 180,316 |
| `discover` | The state after `intro h` | A lemma, its proof and a continuation using it | 90,587 |

For `discover`, the answer separates the contradiction from the final step. The assembler names the intermediate result `p2_bridge`.

```json
{
  "proposition": "False",
  "proof": "(h rfl)",
  "continuation": "\n  exact False.elim p2_bridge"
}
```

The verifier reconstructs this Lean proof from the prefix and the three answer fields.

```lean
by
  intro h
  have p2_bridge : (False : Prop) := (h rfl)
  exact False.elim p2_bridge
```

[These five conversations](https://huggingface.co/datasets/pin-team/Lean-Proof-Corpus/blob/v0.2.0/examples/zero_mem_projectiveCone.jsonl) yield **two Lean programs**. The first four reconstruct the original proof. The fifth adds a `have` step. Across the corpus we count **270,935 distinct programs** by their exact bytes. Different programs can still express the same mathematical argument.

## 3. Verify the complete snapshot

Run these commands from the repository root. The first command uses the Hugging Face CLI. If you already have the complete snapshot, point `SNAPSHOT` to the directory containing `manifest.json` and skip the download.

```bash
export SNAPSHOT="$PWD/data/Lean-Proof-Corpus-v0.2.0"
hf download pin-team/Lean-Proof-Corpus --repo-type dataset \
  --revision v0.2.0 --local-dir "$SNAPSHOT"
python3 -B src/verify_corpus.py "$SNAPSHOT"
```

The [verifier](src/verify_corpus.py) checks 290 pairs of training and provenance files, reconstructs each proof and checks the hashes against the production records. Its final summary should report `716360` samples, `180348` theorems and `626406` lemma references. This offline check does not invoke Lean. The [verification guide](docs/corpus.md) also shows how to check file integrity and trace a hint back to its source.

## 4. Generate tasks for one module

Follow the [environment setup](docs/reproduce.md) to set `PHYS_REPO` and `LEAN_HOME` and build the pinned dependencies. Review the upstream code before running it in an isolated working directory.

```bash
export MODULE=Physlib.Particles.NeutrinoPhysics.Basic
export FACTORY_HOME="$PWD/out/neutrino"
export WORKERS=1
bash run.sh run
bash run.sh verify
```

Inspect `$FACTORY_HOME/data/summary.json` for coverage and `$FACTORY_HOME/data/failures.jsonl` for failed modules. During release testing this module produced 33 samples. All 29 published samples matched by ID and proof metadata. The public generator omits private evaluation filters, so local counts can differ.

To process the entire pinned Physlib checkout, unset `MODULE`, choose a fresh `FACTORY_HOME` and run `bash run.sh start` with tmux installed. Check progress with `bash run.sh status`. To resume an interrupted run, reuse its output directory and settings.

## 5. Coverage and evaluation

Every theorem has one `whole` sample and at most one sample of each other type. **63,101 theorems** have all five. Use these theorems to compare tasks on the same problems.

![Final counts by task and by number of tasks per theorem](docs/figures/coverage.png)

- **Keep related samples together.** Split by `parent` in the provenance index. For cross-topic evaluation, group related modules or theorem families too. Overlap checks on held-out material can miss equivalent statements written differently.
- **Score assisted proving separately.** Some `plan` hints come from the reference proof. To measure the benefit of a bridge lemma, compare success rates with and without it.

### How much context does a sample need?

The median uncompressed JSONL sample is between 8 and 16 KiB. Count tokens with your training tokenizer before truncating. Keep the final proof step and the end of the answer intact.

![Serialized sample size distribution in KiB](docs/figures/length.png)

## 6. Changes since v0.1.0

| Metric | v0.1.0 | v0.2.0 | Net increase |
|---|---:|---:|---:|
| Training samples | 75,116 | 716,360 | +641,244 |
| Source theorems | 18,279 | 180,348 | +162,069 |
| Theorems with all five tasks | 7,298 | 63,101 | +55,803 |
| Subsets | 3 | 13 | +10 |

The current release keeps 72,865 previous samples, removes 2,251 and adds 643,495. The net increase is 641,244 samples.

[Method](docs/method.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Changelog](CHANGELOG.md)

## 7. License and attribution

Our original contributions are licensed under [Apache-2.0](LICENSE). **Follow the licenses of the upstream repositories and individual files** when using or redistributing proofs, comments and lemma signatures. The [source notice](https://huggingface.co/datasets/pin-team/Lean-Proof-Corpus/blob/v0.2.0/NOTICE.md) identifies the upstream revisions and credits.

See the [licensing guide](LICENSING.md) for code and data attribution.

## 8. Citation

### Lean Proof Factory

If you use the code or dataset, please cite the GitHub repository [wanng-ide/lean-proof-factory](https://github.com/wanng-ide/lean-proof-factory).

Junjie Wang, Baorong Shi, and Yuhan Sun. *Lean Proof Factory*, v0.2.0. PIN Team. GitHub.

```bibtex
@software{wang_shi_sun_lean_proof_factory,
  author       = {Wang, Junjie and Shi, Baorong and Sun, Yuhan},
  title        = {Lean Proof Factory},
  organization = {PIN Team},
  version      = {v0.2.0},
  publisher    = {GitHub},
  url          = {https://github.com/wanng-ide/lean-proof-factory}
}
```

### Riemann-8K

Our five task types and message format draw on [Riemann-8K-SFT](https://huggingface.co/datasets/WaltonFuture/Riemann-8K-SFT/tree/847019cf6c9fa077fb42225fb71547b48bc4b92c). In [their paper](https://arxiv.org/abs/2612.32252), Wei et al. (2026) describe how they extracted intermediate theorems from a Lean formalization of the Riemann hypothesis and verified the resulting training samples in Lean.

If you find the Riemann-8K dataset or its construction method helpful in your research, please also cite the paper.

```bibtex
@article{wei2026riemann8k,
  title   = {{Riemann-8K}: Mining a {Riemann Hypothesis} Formalization for High-Quality Verified Training Data},
  author  = {Wei, Lai and Zou, Xiangyu and Kong, Linghe and Huang, Weiran},
  journal = {arXiv preprint arXiv:2612.32252},
  year    = {2026},
  url     = {https://arxiv.org/abs/2612.32252}
}
```

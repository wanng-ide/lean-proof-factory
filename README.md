# Lean Proof Factory · 716K Training Samples

[中文](README.zh-CN.md) · [Hugging Face](https://huggingface.co/datasets/pin-team/Lean-Proof-Corpus) · [Examples](https://huggingface.co/datasets/pin-team/Lean-Proof-Corpus/blob/main/examples/README.md) · [Statistics](docs/figures/stats.json) · [Licenses and credits](LICENSING.md)

**v0.2.0** · Junjie Wang, Baorong Shi, and Yuhan Sun · PIN Team

Turn Lean 4 declarations into supervised proof tasks and verify an exported corpus offline.

**716,360 training samples** cover **180,348 source theorems** in **13 subsets**. Every theorem includes a whole proof. **63,101** have all five tasks. We built the tasks with Python and Lean, without a teacher model or an external generation API.

![Sample counts and theorem coverage](docs/figures/coverage.png)

Use [the corpus](https://huggingface.co/datasets/pin-team/Lean-Proof-Corpus) to train, or use [the offline verifier](src/verify_corpus.py) to check all 13 subsets with Python 3.9+. The public Lean generator currently runs the pinned Physlib profile. The full multi-repository production scheduler is outside this release.

## One theorem, five tasks

Why does every projective cone contain zero? The [original definition](https://github.com/openai/math/blob/25d68c071b4859f800ddbe07a3d51f37830104d2/lean/OAI/AlgebraicGeometry/ComplexGroups/HolomorphicAlgebraicity/ProjectiveCone.lean) only tests a vector when it is nonzero. At zero, the hypothesis `h : 0 ≠ 0` already gives a contradiction. Here is the theorem with its surrounding module omitted.

```lean
theorem zero_mem_projectiveCone (Z : Set (Projectivization ℂ (ι → ℂ))) :
    (0 : ι → ℂ) ∈ projectiveCone Z := by
  intro h
  exact False.elim (h rfl)
```

| Task | What the model sees | Expected answer |
|---|---|---|
| `whole` | A declaration ending in `?PROOF` | The complete Lean proof above |
| `plan` | The declaration and the signature of `rfl` | The full proof in `proof` |
| `resume` | The prefix through `intro h` and the resulting goal | `exact False.elim (h rfl)` in `completion` |
| `repair` | A failing `assumption` and Lean’s diagnostic | A corrected full proof |
| `discover` | The state after `intro h` | A statement, its proof and a continuation that uses it |

The actual `discover` answer makes the contradiction explicit.

```json
{
  "proposition": "False",
  "proof": "(h rfl)",
  "continuation": "\n  exact False.elim p2_bridge"
}
```

[All five conversations](https://huggingface.co/datasets/pin-team/Lean-Proof-Corpus/blob/main/examples/zero_mem_projectiveCone.jsonl) reconstruct **two distinct Lean programs**. Four tasks share the original proof. The fifth binds `False` to `p2_bridge`. Across the corpus, 716,360 samples reconstruct 270,935 byte-distinct programs. Program counts do not measure mathematical independence.

## Verify a downloaded v0.2.0 snapshot

Run from the repository root. The verifier uses only the Python standard library.

```bash
export SNAPSHOT="/path/to/Lean-Proof-Corpus"
python3 -B src/verify_corpus.py "$SNAPSHOT"
```

This checks all 290 pairs of compressed training and provenance files, recomputes message, prompt and program hashes, checks task coverage and follows all 626,406 hint references. See the [verification guide](docs/corpus.md) for checksums and the distinction between offline checks and Lean replay.

## How verification works

![Generation and filtering](docs/figures/pipeline.png)

1. **Generate.** Python fixes the source revision and imports. Lean supplies declaration boundaries, proof states and visible signatures. Some hints reflect constants used by the reference proof, so `plan` measures assisted proving.
2. **Replay.** During production, Lean checked reconstructed proofs and allowed axioms. Continuations used captured goals. Repairs required a reproducible error. Discovery answers had to use the intermediate lemma. Use of a lemma alone does not demonstrate a reduction in proof difficulty.
3. **Integrate.** Of 728,238 inputs, screening removed 11,350 for copyability or source-related signals. We withheld 498 samples with no surviving whole proof and 30 more from eight cross-machine collisions. The final snapshot retains 98.37%.
4. **Audit.** We matched programs against production receipts, checked frozen evaluation exclusions and recompiled 108 repaired Mathlib modules. We did not recompile every historical proof during packaging. Exact and normalized checks can miss semantic overlap.

## Generate a module locally

Follow the [Physlib setup](docs/reproduce.md) to set `PHYS_REPO` and `LEAN_HOME` first. Lean projects can execute build code. Use trusted sources and an isolated working directory.

```bash
export MODULE=Physlib.Particles.NeutrinoPhysics.Basic
export FACTORY_HOME="$PWD/out/neutrino"
export WORKERS=1
bash run.sh run
bash run.sh verify
```

For the full supported profile, choose a new output directory, unset `MODULE` and use `bash run.sh start` in a tmux-enabled environment. Monitor with `bash run.sh status`. The public filter tables omit private evaluation inputs, so locally generated totals may differ.

[Method](docs/method.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Changelog](CHANGELOG.md)

## Release comparison

| Metric | v0.1.0 | v0.2.0 | Net increase |
|---|---:|---:|---:|
| Training samples | 75,116 | 716,360 | +641,244 |
| Source theorems | 18,279 | 180,348 | +162,069 |
| Theorems with all five tasks | 7,298 | 63,101 | +55,803 |
| Subsets | 3 | 13 | +10 |

## Sample size

The median serialized training sample falls in the 8–16 KiB range. Measure token lengths with your own tokenizer before truncating proof contexts.

![Sample sizes](docs/figures/length.png)

## License and attribution

The project's original contributions are licensed under [Apache-2.0](LICENSE). **Follow upstream repository licenses and file-specific terms.** See [source credits and changes](LICENSING.md) and [the dataset notice](https://huggingface.co/datasets/pin-team/Lean-Proof-Corpus/blob/main/NOTICE.md). It maps every explicit lemma hint to a pinned module. This task-generation method makes no claim about how upstream authors produced their proofs.

## Citation

### Lean Proof Factory

For both the code and data, please cite the GitHub repository [wanng-ide/lean-proof-factory](https://github.com/wanng-ide/lean-proof-factory).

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

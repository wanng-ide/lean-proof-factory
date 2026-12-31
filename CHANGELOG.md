# Release notes

## v0.2.0 · Lean Proof Corpus 716K

- Authors for this release are Junjie Wang, Baorong Shi, and Yuhan Sun of PIN Team.
- 716,360 samples from 180,348 source theorems across 13 configurations. 63,101 have all five tasks.
- 72,865 samples retained from v0.1.0, 2,251 removed and 643,495 added. Use the full snapshot alone.
- Compressed JSONL with 290 paired training and provenance files. Read `data/` only for training.
- [Offline verification](docs/corpus.md) of message IDs, proof reconstruction, source metadata and hint attribution. This verifier supports the complete snapshot. Local generation supports the pinned Physlib profile.
- New English and Chinese figures, a five-task example and upstream license and modification records. The companion dataset includes per-candidate signature provenance.

## v0.1.0 · Lean Proof Corpus 75K

- One pinned production profile covering Physlib, PhyslibAlpha and QuantumInfo.
- Five supervised task constructors, original instructions, Lean replay and content-addressed local checkpoints.
- Dataset export, offline verification, file-review exclusions and fresh-module comparison.
- Companion dataset [pin-team/Lean-Proof-Corpus](https://huggingface.co/datasets/pin-team/Lean-Proof-Corpus) with 75,116 training samples. The SHA-256 of the ordered concatenation of the three training files (Physlib, PhyslibAlpha, QuantumInfo) is `7f7ec6f23c015ec06606e72c4c83e5a09495898776ab51741510e4e8da14c0d5`. The corresponding concatenated provenance SHA-256 is `7876f0ea2df0604fdbcb815a0eb27ab8c5c45cd13bae04ca6568df4f5ff3387d`.
- Three non-overlapping data subsets, five worked examples from one parent, bilingual documentation and charts, sample-level checks and GitHub citation metadata.

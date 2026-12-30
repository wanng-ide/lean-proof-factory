# Release notes

## Unreleased

- Show the rounded number of training samples in the English and Chinese README titles.
- Adopt Apache-2.0 for the project’s original contributions and document upstream obligations. Training files and provenance indexes are unchanged.

## v0.1.0 · Lean-Proof-Corpus-75K

- One pinned production profile covering Physlib, PhyslibAlpha and QuantumInfo.
- Five supervised task constructors, original instructions, Lean replay and content-addressed local checkpoints.
- Dataset export, offline verification, file-review exclusions and fresh-module comparison.
- Companion dataset [pin-team/Lean-Proof-Corpus](https://huggingface.co/datasets/pin-team/Lean-Proof-Corpus) with 75,116 training samples. The SHA-256 of the ordered concatenation of the three training files (Physlib, PhyslibAlpha, QuantumInfo) is `7f7ec6f23c015ec06606e72c4c83e5a09495898776ab51741510e4e8da14c0d5`. The corresponding concatenated provenance SHA-256 is `7876f0ea2df0604fdbcb815a0eb27ab8c5c45cd13bae04ca6568df4f5ff3387d`.
- Three non-overlapping data subsets, five worked examples from one parent, bilingual documentation and charts, sample-level checks and GitHub citation metadata. Authors are Junjie Wang and Yuhan Sun of PIN Team.
- No public release yet. Private review includes hosted CI for Python 3.9 and 3.12. A full cold-start acceptance run remains separate.

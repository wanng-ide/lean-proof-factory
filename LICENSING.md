# License and upstream terms

Lean Proof Factory’s original code, templates and documentation are licensed under the [Apache License, Version 2.0](LICENSE). This includes our original contributions to v0.1.0. The [companion dataset](https://huggingface.co/datasets/pin-team/Lean-Proof-Corpus) uses Apache-2.0 for its original compilation, instructions and annotations.

## Using upstream material

**Follow each source repository’s license and any file-specific terms.** Upstream authors retain their rights in the source code, proofs, comments, signatures and excerpts. Running the generator or replaying a proof with Lean does not change those terms.

- For the worked example, consult [NOTICE](NOTICE) and the [pinned Physlib file](https://github.com/leanprover-community/physlib/blob/272362610c71f9f131cfb2fa6ab7fc03364dd355/Physlib/Particles/NeutrinoPhysics/Basic.lean).
- For the corpus, use [the dataset notices](https://huggingface.co/datasets/pin-team/Lean-Proof-Corpus/blob/main/NOTICE.md) and the source paths in `provenance/<subset>/index.jsonl`. Use the pinned revision in `manifest.json` to check the relevant files.
- For a new library, inspect the repository license, individual file headers and attribution notices before distributing the output. Keep the applicable license texts, credits and change notices. See [Apache-2.0, section 4](https://www.apache.org/licenses/LICENSE-2.0#redistribution).

The compiler and upstream library checkouts are separate dependencies with their own licenses.

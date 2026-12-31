# From a Lean theorem to five tasks

> This guide describes the pinned Physlib generator. In this guide only, `SNAPSHOT` refers to the v0.1.0 layout. For the 13-subset v0.2.0 dataset, use [the corpus verifier](corpus.md).

## Why keep a parent ID?

A successful proof can teach different skills. The input distribution changes when we reveal a lemma signature or a verified prefix. The assembled program may stay exactly the same. Count training samples, theorem declarations and proof fingerprints separately. Group samples from the same theorem and dependency family together when splitting data for training and evaluation.

## Source and evidence

| Phase | Implementation | Evidence or rejection |
|---|---|---|
| Lock and schedule | `engine.py`, `control.py` | Pin Git revision and package graph, verify source bytes, then schedule explicit imports. Block descendants of failed builds. |
| Locate declarations | `Check.lean`, `scan.py` | Use the Lean frontend to identify declaration and assignment positions. A textual header count is only an estimate. |
| Capture state | `harvest.lean`, `guard.lean` | Collect tactic boundaries, goals and used signatures. Do not infer success from a text match. |
| Propose tasks | `routes.py`, `worker.py` | Construct whole proofs, reference-informed hints, suffixes, bridge candidates and synthetic broken terms. |
| Check | `verify.py`, `worker.py` | Re-elaborate branches from the saved environment before the declaration. Reject errors, changed targets, extra commands, holes or unacceptable axioms. |
| Screen | `policy.py`, `terms.py`, `export.py` | Compare statement and expression fingerprints, check answer overlap and dependencies against configured inputs, deduplicate and log decisions. |
| Reconcile | `review.py`, `dataset.py`, `curate.py` | Check jobs and source bytes, render original prompts, validate the assembled program, apply the separate source review list and write training and provenance files. |

The checker rejects imports of the target's own module. Multiple branches may reuse an immutable prefix. Independent replay here means restoring the pre-declaration state for each candidate. Multiple candidates may share an operating system process. A digest or a successful JSON decode alone is insufficient evidence of mathematical correctness.

## A worked example

[The upstream declaration](https://github.com/leanprover-community/physlib/blob/272362610c71f9f131cfb2fa6ab7fc03364dd355/Physlib/Particles/NeutrinoPhysics/Basic.lean) by Prabhoda Chandra Sarjapur defines a diagonal complex phase matrix. For zero phase, prove it is the identity. Run `python3 src/dataset.py show "$SNAPSHOT" diagPhase_zero` to inspect the five actual payloads. The table summarizes them.

| View | Relevant information | Expected operation |
|---|---|---|
| Whole | Goal about the zero phase | Use matrix extensionality and simplify. |
| Plan | Includes `Matrix.ext` | Generate the complete right-hand side with visible hints. |
| Resume | After `ext i j` the goal is entrywise equality | Supply only the indentation-sensitive simplification step. |
| Discover | Original equality goal | Prove a universally quantified entrywise equality, introduce it as `p2_bridge`, then apply it to the two indices. |
| Repair | After extensionality, `constructor` fails | Read the first diagnostic and return the entire corrected proof. |

## Schema and joins

A training line is a JSON object with exactly `id` and `messages`. The outer ID hashes the sorted, compact UTF-8 JSON encoding of the three messages. Structured task inputs also include a shorter ID derived from the input excluding that ID. Replacing instructions changes the outer ID. The parent ID hashes the upstream repository key, revision, path and fully qualified target. A program digest hashes the assembled source through the proof. Binding-aware expression hashes and coarser shape hashes are additional comparison signals, not mathematical equivalence tests.

`contract.py` is the executable schema. The user message in `whole` contains a Lean fence ending with `?PROOF`. The other four use a JSON payload following the literal marker `Task input (data):` and a newline. The assistant begins with the empty delimiter `<think></think>` and two newlines. There is no private reasoning trace.

| Task | Added input fields | Output | Additional evidence |
|---|---|---|---|
| whole | source context | proof term | reference program and type |
| plan | candidates | proof | reference-used signatures rechecked |
| resume | proof_prefix, goals | completion | goal at the matching byte position |
| discover | proof_prefix, goals | proposition, proof, continuation | bridge is a proposition, checked, used, and passes triviality filters |
| repair | broken_proof, diagnostic | proof | failed term observed twice with matching first error |

An accepted bridge can still be redundant. A visible lemma can be helpful without being the next applicable tactic. Repair negatives are synthesized. No step here measures model learning gains.

## Independence and limitations

The curated candidate was created with historical overlap checks. The public checkout deliberately contains empty evaluation fingerprints. Populate and lock your own local policy before benchmark-facing production. Do not commit private fingerprints. Group parents and related modules, check transitive imports, and inspect captured source prefixes for evaluation content. Corpus-level generalization, absence of contamination from unrelated pretraining sets and legal clearance cannot be inferred from Lean checks.

The message layout is informed by [the public Riemann-8K-SFT snapshot](https://huggingface.co/datasets/WaltonFuture/Riemann-8K-SFT/tree/847019cf6c9fa077fb42225fb71547b48bc4b92c). The standalone data file preserves the chat task shapes. A separate provenance index and manifest support auditing. The exact upstream prompts, teacher reasoning and undisclosed generation strategy are outside this implementation.

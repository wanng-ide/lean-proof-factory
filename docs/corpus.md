# Verify the 716K snapshot

Use a complete v0.2.0 download of [pin-team/Lean-Proof-Corpus](https://huggingface.co/datasets/pin-team/Lean-Proof-Corpus). Use the same revision for training files, indexes, licenses and checksums. `SNAPSHOT` is the path containing `manifest.json`. No toolchain or model is needed to read the data.

## 1. Check the distribution

```bash
export SNAPSHOT="/path/to/Lean-Proof-Corpus"
(cd "$SNAPSHOT" && shasum -a 256 -c SHA256SUMS)
python3 -B src/verify_corpus.py "$SNAPSHOT"
```

Use `sha256sum -c SHA256SUMS` on systems with GNU coreutils. Compare the digest of the checksum list with the value in [the release record](release-digest.md) from a trusted checkout. File checksums detect corruption. They do not authenticate a publisher on their own.

The Python verifier recomputes IDs from canonical message JSON, pairs training and provenance files, checks source paths and hashes against the module index, reconstructs programs, checks recorded axiom names, enforces one task of each kind at most per theorem and checks counts. It verifies each candidate's signature text, key, sample ID and module mapping. The expected totals are 716,360 samples, 180,348 theorems and 626,406 explicit hints.

These checks verify consistency with the supplied evidence. They do not rerun Lean, fetch upstream Git objects, execute the private overlap filters or prove the absence of semantically equivalent statements.

## 2. Inspect the example

```bash
PYTHONPATH=src python3 -B - "$SNAPSHOT" <<'PY'
import json, sys
from pathlib import Path
from contract import parse, assemble, sha

base = Path(sys.argv[1]) / "examples"
programs = set()
for line in (base / "zero_mem_projectiveCone.jsonl").read_text(encoding="utf8").splitlines():
    sample = json.loads(line)
    task, query, answer = parse(sample, local=True)
    program = assemble(task, query, answer)
    programs.add(sha(program))
    print(task, sample["id"], sha(program))
assert len(programs) == 2
PY
```

The data card includes the corresponding statement and exact bridge answer. The complete conversations include source context, unlike the short README excerpt.

## 3. Trace a hint

For the example, `plan` candidate `L0` resolves to `Init.Prelude` from the Lean 4.34.1 distribution. Read the [dataset notice](https://huggingface.co/datasets/pin-team/Lean-Proof-Corpus/blob/main/NOTICE.md) at the matching snapshot for attribution details.

```bash
python3 -B - "$SNAPSHOT" <<'PY'
from pathlib import Path
import csv, gzip, json, sys
root = Path(sys.argv[1])
lic = root / "licenses"
index = json.loads((root / "examples/zero_mem_projectiveCone.index.json").read_bytes())
rid = next(x["id"] for x in index["records"] if x["task"] == "plan")
with gzip.open(lic / "hints.tsv.gz", "rt", encoding="utf8") as f:
    sid = next(row["source_id"] for row in csv.DictReader(f, delimiter="\t")
               if row["id"] == rid and row["key"] == "L0")
with gzip.open(lic / "modules.jsonl.gz") as f:
    item = next(x for x in map(json.loads, f) if x["source_id"] == sid)
repo = json.loads((lic / "repositories.json").read_bytes())[item["source"]]
print(repo["url"], repo["revision"], item["path"], item["licenses"], item["credits"])
PY
```

## 4. Reproduce figures and tests

Install Pillow to redraw the figures. Use Arial or DejaVu Sans. To select a Chinese font explicitly, set `CJK_FONT` to a CJK font file. The three charts in each language use [statistics](figures/stats.json) and [screening counts](figures/production.json). The verifier prints the serialized size histogram. Bucket `k` counts messages with a serialized sample size greater than 2^(k−1) and at most 2^k bytes, including the trailing newline. The version comparison table uses the v0.1.0 and v0.2.0 manifests. The screening counts come from the producer, since excluded material is omitted.

```bash
python3 -B src/plot_corpus.py
PYTHONPATH=src FACTORY_HOME="$(mktemp -d)" python3 -B -m unittest discover -s tests -v
python3 -B tests/boundary.py
```

The last command runs in a Git checkout. For a local Lean replay with the published generator, see [the pinned Physlib guide](reproduce.md).

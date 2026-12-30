# Safe use

Lean sources, packages and build commands can execute code. Inspect origins, use immutable revisions and build in a disposable isolated environment without unrelated credentials or writable personal files. The resource limits in this repository do not isolate arbitrary code.

For offline inspection, use `src/dataset.py check`. Do not execute generated proofs from untrusted files. Compare the expected artifact hash against a separately authenticated release record before use. Never submit credentials, private proof data, sensitive diagnostics or undisclosed security issues in a public issue. A private reporting channel must be configured before release.

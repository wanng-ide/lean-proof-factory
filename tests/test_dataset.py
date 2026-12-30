import json, tempfile, unittest
from pathlib import Path
from dataset import (
    BAD,
    render,
    parse,
    assemble,
    Summary,
    sha,
    canonical,
    PROFILE,
    check,
    INDEX,
    DATA,
    TEMPLATES,
    digest,
)
from curate import curate


class Format(unittest.TestCase):
    def setUp(self):
        self.q = {"context": "lemma example_fact : True := "}
        self.row = render("whole", self.q, "by trivial")
        path = "Physlib/Example.lean"
        target = "example_fact"
        self.i = dict(
            parent=sha(canonical(["physlib", PROFILE["revision"], path, target])),
            module="Physlib.Example",
            path=path,
            task="whole",
            target=target,
            source=sha("file"),
            type=sha("type"),
            shape=sha("shape"),
            method="source",
            proof=sha("proof"),
            receipt=sha("receipt"),
            axioms=[],
            id=self.row["id"],
            program=sha(self.q["context"] + "by trivial"),
        )

    def test_five_roundtrips(self):
        cases = [
            ("whole", {}, "by trivial"),
            (
                "plan",
                {
                    "candidates": [
                        dict(
                            key="L0",
                            module="Init",
                            signature="theorem True.intro : True",
                        )
                    ]
                },
                {"proof": "by trivial"},
            ),
            (
                "resume",
                {"proof_prefix": "by\n  ", "goals": ["⊢ True"]},
                {"completion": "trivial"},
            ),
            (
                "discover",
                {"proof_prefix": "by\n  ", "goals": ["⊢ True"]},
                {
                    "proposition": "1 = 1",
                    "proof": "by rfl",
                    "continuation": "\n  trivial",
                },
            ),
            (
                "repair",
                {"broken_proof": "by rfl", "diagnostic": ["error"]},
                {"proof": "by trivial"},
            ),
        ]
        for t, extra, a in cases:
            q = dict(self.q, **extra)
            self.assertEqual(assemble(*parse(render(t, q, a), True)), assemble(t, q, a))

    def test_duplicate(self):
        x = Summary()
        x.add(self.row, self.i)
        with self.assertRaises(ValueError):
            x.add(self.row, self.i)

    def test_program_changed(self):
        with self.assertRaises(ValueError):
            Summary().add(self.row, dict(self.i, program=sha("changed")))

    def test_bad_axiom(self):
        with self.assertRaises(ValueError):
            Summary().add(self.row, dict(self.i, axioms=["sorryAx"]))

    def test_url_and_paths(self):
        self.assertFalse(BAD.search(b"https://example.org/mac/users/gjs/"))
        self.assertTrue(BAD.search(b'"' + b"/Users/" + b'local/doc"'))

    def test_snapshot(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "raw"
            out = Path(td) / "curated"
            (root / "provenance").mkdir(parents=True)
            (root / DATA).write_text(canonical(self.row) + "\n")
            (root / INDEX).write_text(canonical(self.i) + "\n")
            (root / "manifest.json").write_text(
                canonical(
                    dict(
                        schema="lean-proof-tasks/1",
                        upstream=PROFILE,
                        counts=dict(rows=1),
                        instructions_sha256=sha(canonical(TEMPLATES)),
                        files={p: digest(root / p) for p in [DATA, INDEX]},
                    )
                )
            )
            curate(root, out)
            check(out)
            (out / DATA).write_text("")
            with self.assertRaises(ValueError):
                check(out)

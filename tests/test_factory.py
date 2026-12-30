"""Hermetic queue and contract tests. No real project cache is used."""

import sys, tempfile, unittest, os, json
from pathlib import Path
from unittest.mock import patch
import engine as e
from teacher import request, quarantine
from contract import make, parse, assemble, canonical, sha
from lexer import mask


class Tests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        for k in ["W", "D", "L", "CACHE"]:
            n = self.root / k
            n.mkdir()
            p = patch.object(e, k, n)
            p.start()
            self.addCleanup(p.stop)
        self.calls = []
        self.nodes = {
            s: dict(key=sha(s), size=10, imports=deps)
            for s, deps in [("A", []), ("B", ["A"]), ("C", [])]
        }

    def fake(self, m, v, p, j):
        self.calls.append((m, j))
        e.save(p / "file", v)
        return dict(status="ok", outputs={"file": e.digest(p / "file")})

    def runq(self, fun=None):
        return e.schedule("test", self.nodes, fun or self.fake, 2)

    def test_dependency_order(self):
        self.runq()
        self.assertLess(self.calls.index(("A", 0)), self.calls.index(("B", 0)))

    def test_checkpoint(self):
        self.runq()
        self.calls.clear()
        q = self.runq()
        self.assertFalse(self.calls)
        self.assertEqual(sum(x["hit"] for x in q.values()), 3)

    def test_ir_signature(self):
        p = self.root / "A.ir.sig"
        p.write_bytes(b"sig")
        r = dict(status="ok", key="abc", outputs={"A.ir.sig": e.digest(p)})
        self.assertTrue(e.valid(r, "abc", self.root))
        p.unlink()
        self.assertFalse(e.valid(r, "abc", self.root))

    def test_corrupt_output(self):
        self.runq()
        self.calls.clear()
        (e.W / "test/A/file").write_bytes(b"corrupt")
        self.runq()
        self.assertEqual(self.calls, [("A", 0)])

    def test_truncated_receipt(self):
        self.runq()
        self.calls.clear()
        (e.W / "test/B/done.json").write_bytes(b"{")
        self.runq()
        self.assertEqual(self.calls, [("B", 0)])

    def test_change_key(self):
        self.runq()
        self.calls.clear()
        self.nodes["B"]["key"] = "changed"
        self.runq()
        self.assertEqual(self.calls, [("B", 0)])

    def test_isolation(self):
        def fail(m, v, p, j):
            if m == "A":
                raise ValueError("fixture")
            return self.fake(m, v, p, j)

        r = self.runq(fail)
        self.assertEqual(
            {m: v["status"] for m, v in r.items()},
            {"A": "failed", "B": "blocked", "C": "ok"},
        )
        self.assertEqual(r["B"]["deps"], ["A"])
        self.assertEqual(r["A"]["attempt"], 1)
        self.assertTrue(self.runq()["C"]["hit"])

    def test_pause(self):
        (e.W / "pause").touch()
        with self.assertRaises(SystemExit) as c:
            self.runq()
        self.assertEqual(c.exception.code, 75)
        self.assertEqual(self.calls, [])

    def test_timeout(self):
        r = e.measure(
            [sys.executable, "-c", "import time;time.sleep(10)"],
            os.environ,
            self.root / "log",
            0.1,
        )
        self.assertTrue(r["timeout"] and r["rc"] < 0)

    def test_ps_denied(self):
        with (
            patch.object(e, "RSS_INTERVAL", 0),
            patch.object(
                e.subprocess, "run", side_effect=PermissionError("sandbox")
            ) as denied,
        ):
            r = e.measure(
                [sys.executable, "-c", "import time;time.sleep(0.1)"],
                os.environ,
                self.root / "sample",
                5,
            )
            self.assertEqual(r["rc"], 0)
            self.assertTrue(denied.called)
            self.test_timeout()

    def test_semantics(self):
        q = dict(context="lemma eq (x : Nat) : x = x :=")
        v = dict(input=q, answer=" by rfl", task="whole")
        i = e.read(e.S / "inputs/instructions.json")
        row = make(v, i, "Lean 4.37.1")
        self.assertEqual(assemble(*parse(row, True)), q["context"] + v["answer"])
        row["messages"][2]["content"] += "x"
        with self.assertRaises(ValueError):
            parse(row, True)

    def test_teacher_cannot_publish(self):
        q = request(
            dict(id="x", rev="v", sha="t", module="a", target="x", assign_byte=3),
            "aβ",
            ["plan"],
        )
        a = dict(
            schema="lean.teacher.response.v1",
            request_id=q["request_id"],
            mode="independent",
            model="fixture",
            proof="by rfl",
        )
        self.assertFalse(quarantine(q, a)["publish"])
        with self.assertRaises(ValueError):
            quarantine(q, dict(a, request_id="wrong"))

    def test_comments(self):
        s = "import A\n/- /- hello -/ import B -/\n-- import C\n"
        self.assertTrue(
            "import A" in mask(s)
            and "import B" not in mask(s)
            and "import C" not in mask(s)
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)

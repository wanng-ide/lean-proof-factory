"""Synthetic partition fixtures. No training samples are committed."""

from pathlib import Path
import tempfile, unittest, json
from dataset import DATA, INDEX, PROFILE, digest, paired_rows, validate_files, read
from subsets import split


class Subsets(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.root = Path(td.name)
        self.out = self.root / "out"
        (self.root / "provenance").mkdir()
        names = PROFILE["roots"]
        self.idx = [
            dict(id=str(i), parent=str(i), module=name + ".Fixture", task="whole")
            for i, name in enumerate(names)
        ]

    def export(self):
        for fn, items in [
            (DATA, [{"id": i["id"]} for i in self.idx]),
            (INDEX, self.idx),
        ]:
            (self.root / fn).write_text("".join(json.dumps(i) + "\n" for i in items))
        (self.root / "manifest.json").write_text(
            json.dumps(
                dict(
                    upstream=PROFILE,
                    files={f: digest(self.root / f) for f in [DATA, INDEX]},
                    counts={"scope": {k: 1 for k in PROFILE["roots"]}},
                )
            )
        )
        split(self.root, self.out)

    def test_partition_roundtrip(self):
        self.export()
        self.assertEqual([i for _, i in paired_rows(self.out)], self.idx)
        (self.out / "data/Physlib" / DATA).write_bytes(b"")
        with self.assertRaises(ValueError):
            validate_files(self.out, read(self.out / "manifest.json"))

    def test_duplicate_row(self):
        self.idx[0]["id"] = self.idx[1]["id"]
        with self.assertRaises(ValueError):
            self.export()

    def test_cross_source_parent(self):
        self.idx[0]["parent"] = self.idx[1]["parent"]
        with self.assertRaises(ValueError):
            self.export()

    def test_changed_order(self):
        self.idx.reverse()
        with self.assertRaises(ValueError):
            self.export()

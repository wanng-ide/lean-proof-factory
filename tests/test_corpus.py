"""Negative checks for the link from a plan sample to the pinned source."""
import unittest

from verify_corpus import hint_match, sha


class TestHintMatch(unittest.TestCase):
    def test_mismatches(self):
        hint = dict(key="L0", signature="theorem demo : True")
        fields = ["demo", "L0", sha(hint["signature"]), "S1"]
        hint_match("\t".join(fields) + "\n", "demo", hint, "S1")
        for j in range(4):
            bad = list(fields)
            bad[j] += "x"
            with self.subTest(j=j), self.assertRaises(ValueError):
                hint_match("\t".join(bad), "demo", hint, "S1")

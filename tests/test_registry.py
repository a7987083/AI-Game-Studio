import unittest
from scripts.check_upstreams import load_registry, parse_head

class RegistryTests(unittest.TestCase):
    def test_registry(self):
        self.assertEqual(len(load_registry()), 7)
    def test_head(self):
        self.assertEqual(parse_head("a" * 40 + "\tHEAD\n"), "a" * 40)
    def test_invalid_head(self):
        with self.assertRaises(ValueError):
            parse_head("bad\tHEAD\n")
    def test_no_unapproved_mirrors(self):
        for row in load_registry():
            if not row["redistributionApproved"]:
                self.assertIsNone(row["mirror"])
                self.assertIsNone(row["approvedCommit"])

if __name__ == "__main__":
    unittest.main()

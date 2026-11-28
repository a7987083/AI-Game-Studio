import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from scripts.source_backup import verify_zip, zip_tree


class SourceBackupTests(unittest.TestCase):
    def test_matches_git_tree(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def git(*args):
                return subprocess.check_output(["git", *args], cwd=root, text=True).strip()
            git("init", "-q")
            (root / "a").mkdir()
            (root / "a" / "b.txt").write_bytes(b"hello\n")
            git("add", "a")
            tree = git("write-tree")
            archive = root / "fixture.zip"
            git("archive", "--format=zip", "--prefix=fixture/", f"--output={archive}", tree)
            self.assertEqual(verify_zip(archive, tree)["files"], 1)
            with self.assertRaises(ValueError):
                verify_zip(archive, "0" * 40)

    def test_reject_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "bad.zip"
            with zipfile.ZipFile(archive, "w") as output:
                output.writestr("root/../outside", "bad")
            with self.assertRaises(ValueError):
                zip_tree(archive)

    def test_reject_multiple_roots(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "bad.zip"
            with zipfile.ZipFile(archive, "w") as output:
                output.writestr("root/a", "a")
                output.writestr("other/b", "b")
            with self.assertRaises(ValueError):
                zip_tree(archive)


if __name__ == "__main__":
    unittest.main()

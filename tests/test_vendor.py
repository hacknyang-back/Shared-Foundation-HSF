"""Installing, updating and checking the copy in a product. Needs only Python:  python3 -m unittest tests.test_vendor"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION = (ROOT / "VERSION").read_text().strip()
LOCK = "hn-foundation.lock.json"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def small(to):
    """The package without its fonts."""
    to.mkdir()
    for name in ("VERSION", "LICENSE", "NOTICE"):
        shutil.copyfile(ROOT / name, to / name)
    shutil.copytree(ROOT / "dist", to / "dist")
    shutil.copytree(ROOT / "tools", to / "tools", ignore=shutil.ignore_patterns("__pycache__"))
    (to / "fonts").mkdir()
    (to / "fonts/SHA256SUMS").write_text("")


class Case(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.to = Path(d.name) / "static/hn"

    def vendor(self, *a, root=ROOT):
        return subprocess.run([sys.executable, "-B", str(root / "tools/vendor.py"), str(self.to), *a], capture_output=True, text=True)

    def lock(self):
        return json.loads((self.to / LOCK).read_text())

    def files(self):
        return {str(p.relative_to(self.to)): sha(p) for p in self.to.rglob("*") if p.is_file()}

    def as_1_0_0(self, fonts):
        """What vendor.py of 1.0.0 left in a product: other contents, a lock without 'fonts' and 'only'."""
        (self.to / "dist").mkdir(parents=True)
        (self.to / "dist/hn-foundation.css").write_text("/* 1.0.0 */")
        (self.to / "dist/gone-since.css").write_text("/* 1.0.0 */")
        if fonts:
            (self.to / "fonts").mkdir()
            shutil.copyfile(ROOT / "fonts/PretendardVariable.woff2", self.to / "fonts/PretendardVariable.woff2")
        names = [str(p.relative_to(self.to)) for p in self.to.rglob("*") if p.is_file()]
        (self.to / LOCK).write_text(json.dumps({"package": "hacknyang-shared-foundation", "version": "1.0.0", "commit": "0" * 40, "files": {n: sha(self.to / n) for n in names}}))


class Vendor(Case):
    def test_update_from_1_0_0_keeps_the_choice_about_fonts(self):
        for fonts in (False, True):
            with self.subTest(fonts=fonts):
                shutil.rmtree(self.to, ignore_errors=True)
                self.as_1_0_0(fonts)
                r = self.vendor("--check")
                self.assertEqual((r.returncode, "1.0.0" in r.stdout), (3, True), r.stdout)
                before = self.files()
                self.assertEqual(self.vendor("--dry-run").returncode, 0)
                self.assertEqual(self.files(), before)
                self.assertEqual(self.vendor().returncode, 0)
                self.assertEqual((self.lock()["fonts"], (self.to / "fonts/PretendardVariable.woff2").exists(), (self.to / "dist/gone-since.css").exists()), ("full" if fonts else "none", fonts, False))
                self.assertEqual(self.vendor("--check").returncode, 0)
                self.assertEqual(subprocess.run(["sha256sum", "--quiet", "-c", "SHA256SUMS"], cwd=self.to / "dist").returncode, 0)

    def test_choices_are_remembered(self):
        self.assertEqual(self.vendor("--only", "dist/hn-tokens.css,dist/tokens.json").returncode, 0)
        self.assertEqual(sorted(self.lock()["files"]), ["LICENSE", "NOTICE", "dist/hn-tokens.css", "dist/tokens.json"])
        self.assertEqual(self.vendor().returncode, 0)
        self.assertEqual(len(self.lock()["files"]), 4)
        self.assertEqual(self.vendor("--only", "all", "--fonts", "subset").returncode, 0)
        have = self.files()
        self.assertTrue("fonts/pretendard-subset/hn-fonts-subset.css" in have and "fonts/PretendardVariable.woff2" not in have and "dist/hn-boot.js" in have)
        self.assertEqual((self.vendor().returncode, self.files()), (0, have))          # a plain update keeps the subset
        self.assertEqual(self.vendor("--fonts", "none").returncode, 0)
        self.assertEqual([f for f in self.files() if f.startswith("fonts/")], [])
        self.assertIn("not in this package", self.vendor("--only", "dist/nothing.css").stderr)

    def test_an_empty_choice_removes_nothing(self):
        self.vendor()
        before = self.files()
        for nothing in ("", " , "):
            self.assertEqual(self.vendor("--only", nothing).returncode, 2)
        self.assertEqual(self.files(), before)
        self.vendor("--only", "dist/hn-tokens.css")
        self.vendor("--only", "all")
        self.assertEqual(self.files(), before)                     # everything means the fonts too

    def test_the_lock_names_the_commit_only_when_it_is_true(self):
        with tempfile.TemporaryDirectory() as d:
            copy = Path(d) / "pkg"
            small(copy)
            self.vendor("--no-fonts", root=copy)
            self.assertIsNone(self.lock()["commit"])               # neither a release nor a clone
            (copy / "COMMIT").write_text("a" * 40 + "\n")            # what git archive writes
            self.vendor("--no-fonts", root=copy)
            self.assertEqual(self.lock()["commit"], "a" * 40)
            (copy / "COMMIT").unlink()
            git = lambda *a: subprocess.run(["git", "-C", str(copy), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *a], check=True, capture_output=True, text=True).stdout.strip()
            git("init", "-q")
            git("add", "-A")
            git("commit", "-qm", "x")
            self.vendor("--no-fonts", root=copy)
            self.assertEqual(self.lock()["commit"], git("rev-parse", "HEAD"))
            (copy / "NOTICE").write_text("changed")
            self.vendor("--no-fonts", root=copy)
            self.assertIsNone(self.lock()["commit"])

    def test_a_full_disk_leaves_the_product_as_it_was(self):
        self.as_1_0_0(False)
        before = self.files()
        with tempfile.TemporaryDirectory() as d:
            copy = Path(d) / "pkg"
            small(copy)
            tool = copy / "tools/vendor.py"
            for error in ("OSError(28, 'No space left')", "KeyboardInterrupt()"):
                tool.write_text((ROOT / "tools/vendor.py").read_text().replace("            shutil.copyfile(ROOT / f, t)\n", f"            shutil.copyfile(ROOT / f, t)\n            if f.endswith('.js'): raise {error}\n"))
                self.assertNotEqual(self.vendor(root=copy).returncode, 0)
                self.assertEqual(self.files(), before)

    def test_a_planted_link_is_not_followed(self):
        self.vendor("--no-fonts")
        victim = self.to.parent / "product.css"
        victim.write_text("own")
        css = self.to / "dist/hn-foundation.css"
        css.unlink()
        (self.to / "dist/hn-foundation.css.hn-new").symlink_to(victim)
        self.assertEqual(self.vendor().returncode, 0)
        self.assertEqual((victim.read_text(), css.is_symlink(), self.vendor("--check").returncode), ("own", False, 0))
        (self.to / (LOCK + ".hn-new")).symlink_to(victim)
        self.assertEqual(self.vendor().returncode, 0)
        self.assertEqual((victim.read_text(), (self.to / LOCK).is_symlink(), self.vendor("--check").returncode), ("own", False, 0))

    def test_a_broken_lock_is_said_plainly(self):
        self.vendor("--no-fonts")
        for text in ("{", "[]", "{}", '{"files": {}}'):
            (self.to / LOCK).write_text(text)
            for a in ((), ("--check",)):
                r = self.vendor(*a)
                self.assertEqual((r.returncode, "cannot be read" in r.stdout, r.stderr), (1, True, ""), text)

    def test_edited_missing_and_forged_files_are_found(self):
        self.vendor("--no-fonts")
        css = self.to / "dist/hn-foundation.css"
        css.write_text(css.read_text() + "/* edit */")
        self.assertEqual((self.vendor("--check").returncode, self.vendor().returncode), (1, 1))
        self.assertTrue(css.read_text().endswith("/* edit */"))
        lock = self.lock()                                         # somebody edits the file and the lock
        lock["files"]["dist/hn-foundation.css"] = sha(css)
        (self.to / LOCK).write_text(json.dumps(lock))
        r = self.vendor("--check")
        self.assertEqual((r.returncode, "not what" in r.stdout), (1, True), r.stdout)
        css.unlink()
        self.assertIn("missing", self.vendor("--check").stdout)
        self.assertEqual((self.vendor().returncode, self.vendor("--check").returncode), (0, 0))          # an update brings a lost file back

    def test_a_lock_cannot_reach_outside_its_folder(self):
        self.vendor("--no-fonts")
        victim = self.to.parent / "product.js"
        victim.write_text("own")
        for name in ("../product.js", str(victim), "dist/../../product.js"):
            lock = self.lock()
            lock["files"] = {**lock["files"], name: sha(victim)}
            (self.to / LOCK).write_text(json.dumps(lock))
            for a in ((), ("--check",)):
                r = self.vendor(*a)
                self.assertTrue(r.returncode and "outside" in r.stderr, (name, r.stdout, r.stderr))
            self.assertEqual(victim.read_text(), "own")
            del lock["files"][name]
            (self.to / LOCK).write_text(json.dumps(lock))
        shutil.rmtree(self.to / "dist")
        elsewhere = self.to.parent / "elsewhere"
        elsewhere.mkdir()
        os.symlink(elsewhere, self.to / "dist")
        self.assertIn("outside", self.vendor().stderr)
        self.assertEqual(list(elsewhere.iterdir()), [])

    def test_a_damaged_package_is_not_installed(self):
        with tempfile.TemporaryDirectory() as d:
            copy = Path(d) / "pkg"
            small(copy)
            self.assertEqual(self.vendor("--no-fonts", root=copy).returncode, 0)
            shutil.rmtree(self.to)
            js = copy / "dist/hn-foundation.js"
            js.write_text(js.read_text()[:-100])
            r = self.vendor("--no-fonts", root=copy)
            self.assertTrue(r.returncode and "damaged" in r.stderr and not self.to.exists(), r.stderr)

    def test_an_update_that_was_cut_off_can_be_run_again(self):
        self.as_1_0_0(False)
        shutil.copyfile(ROOT / "dist/hn-foundation.css", self.to / "dist/hn-foundation.css")          # new file there, old lock
        self.assertEqual(self.vendor().returncode, 0)
        self.assertEqual((self.vendor("--check").returncode, self.lock()["version"]), (0, VERSION))

    def test_files_of_the_product_stay(self):
        self.to.mkdir(parents=True)
        (self.to / "LICENSE").write_text("the product's own")
        r = self.vendor("--no-fonts")
        self.assertEqual((r.returncode, "not from this package" in r.stdout, list(self.files())), (1, True, ["LICENSE"]))
        (self.to / "LICENSE").unlink()
        self.vendor("--no-fonts")
        (self.to / "own.js").write_text("own")
        lock = self.lock()                                         # a lock that claims a file of the product
        lock["files"]["own.js"] = sha(self.to / "own.js")
        (self.to / LOCK).write_text(json.dumps(lock))
        self.assertEqual((self.vendor().returncode, (self.to / "own.js").read_text(), "own.js" in self.lock()["files"]), (0, "own", False))


if __name__ == "__main__":
    unittest.main()

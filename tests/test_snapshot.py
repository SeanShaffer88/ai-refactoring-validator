import os
import subprocess
import tempfile
import unittest

from ai_refactoring_validator.snapshot import (
    FileBackup,
    apply_patch,
    is_git_repo,
    parse_patch_files,
)

PATCH = """\
diff --git a/calc.py b/calc.py
index 1111111..2222222 100644
--- a/calc.py
+++ b/calc.py
@@ -1,2 +1,2 @@
 def add(a, b):
-    return a + b
+    return a - b
diff --git a/new_file.py b/new_file.py
new file mode 100644
index 0000000..3333333
--- /dev/null
+++ b/new_file.py
@@ -0,0 +1 @@
+print("hi")
"""


class TestParsePatchFiles(unittest.TestCase):
    def test_extracts_targets(self):
        self.assertEqual(parse_patch_files(PATCH), ["calc.py", "new_file.py"])

    def test_dev_null_ignored(self):
        self.assertEqual(parse_patch_files("--- /dev/null\n+++ /dev/null\n"), [])


class TestFileBackup(unittest.TestCase):
    def test_restore_modified_and_created_files(self):
        with tempfile.TemporaryDirectory() as project:
            with open(os.path.join(project, "calc.py"), "w") as fh:
                fh.write("original")
            backup = FileBackup(project)
            backup.backup(["calc.py", "new_file.py"])
            with open(os.path.join(project, "calc.py"), "w") as fh:
                fh.write("changed")
            with open(os.path.join(project, "new_file.py"), "w") as fh:
                fh.write("brand new")
            backup.restore()
            with open(os.path.join(project, "calc.py")) as fh:
                self.assertEqual(fh.read(), "original")
            self.assertFalse(os.path.exists(os.path.join(project, "new_file.py")))


class TestGitApply(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.project = os.path.join(self.tmp, "proj")
        os.makedirs(self.project)
        with open(os.path.join(self.project, "calc.py"), "w") as fh:
            fh.write("def add(a, b):\n    return a + b\n")
        subprocess.run(["git", "init", "-q"], cwd=self.project, check=True)
        subprocess.run(["git", "add", "-A"], cwd=self.project, check=True)
        subprocess.run(
            ["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "init"],
            cwd=self.project,
            check=True,
        )

    def tearDown(self):
        import shutil

        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_is_git_repo(self):
        self.assertTrue(is_git_repo(self.project))
        self.assertFalse(is_git_repo(self.tmp))

    def test_apply_patch_modifies_file(self):
        patch_path = os.path.join(self.tmp, "edit.diff")
        with open(patch_path, "w") as fh:
            fh.write(PATCH)
        apply_patch(self.project, patch_path)
        with open(os.path.join(self.project, "calc.py")) as fh:
            self.assertIn("a - b", fh.read())
        self.assertTrue(os.path.exists(os.path.join(self.project, "new_file.py")))

    def test_apply_bad_patch_raises(self):
        patch_path = os.path.join(self.tmp, "bad.diff")
        with open(patch_path, "w") as fh:
            fh.write("diff --git a/nope.py b/nope.py\n+++ b/nope.py\n@@ -1 +1 @@\n-x\n+y\n")
        with self.assertRaises(RuntimeError):
            apply_patch(self.project, patch_path)


if __name__ == "__main__":
    unittest.main()

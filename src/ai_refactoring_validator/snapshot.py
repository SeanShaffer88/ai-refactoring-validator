import os
import re
import shutil
import subprocess
import tempfile

_DIFF_TARGET = re.compile(r"^\+\+\+\s+(?:b/)?(?P<path>.+?)(?:\t.*)?$")


def parse_patch_files(patch_text):
    files = []
    for line in patch_text.splitlines():
        m = _DIFF_TARGET.match(line)
        if m and m.group("path") != "/dev/null":
            files.append(m.group("path"))
    return files


class FileBackup:
    def __init__(self, project_dir):
        self.project_dir = os.path.abspath(project_dir)
        self.root = tempfile.mkdtemp(prefix="ai-refactoring-validator-backup-")
        self.saved = []
        self.created = []

    def backup(self, rel_paths):
        for rel in rel_paths:
            src = os.path.join(self.project_dir, rel)
            if os.path.isfile(src):
                dst = os.path.join(self.root, rel)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(src, dst)
                self.saved.append(rel)
            else:
                self.created.append(rel)

    def restore(self):
        for rel in self.saved:
            src = os.path.join(self.root, rel)
            dst = os.path.join(self.project_dir, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
        for rel in self.created:
            dst = os.path.join(self.project_dir, rel)
            if os.path.isfile(dst):
                os.unlink(dst)
        shutil.rmtree(self.root, ignore_errors=True)


def is_git_repo(project_dir):
    try:
        proc = subprocess.run(
            ["git", "-C", os.path.abspath(project_dir), "rev-parse", "--is-inside-work-tree"],
            capture_output=True,
            timeout=15,
        )
        return proc.returncode == 0 and proc.stdout.strip() == b"true"
    except (OSError, subprocess.TimeoutExpired):
        return False


def apply_patch(project_dir, patch_file):
    project_dir = os.path.abspath(project_dir)
    if is_git_repo(project_dir):
        proc = subprocess.run(
            ["git", "-C", project_dir, "apply", "--whitespace=fix", os.path.abspath(patch_file)],
            capture_output=True,
            text=True,
            timeout=60,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"git apply failed: {proc.stderr.strip() or proc.stdout.strip()}")
        return
    proc = subprocess.run(
        ["patch", "-p1", "--forward", "-i", os.path.abspath(patch_file)],
        cwd=project_dir,
        capture_output=True,
        text=True,
        timeout=60,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"patch failed: {proc.stderr.strip() or proc.stdout.strip()}")

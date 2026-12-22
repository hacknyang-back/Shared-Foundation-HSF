#!/usr/bin/env python3
"""Make the release archive from a commit, so the archive and the code are the same by construction.

  python3 tools/release.py v1.1.0                  → release/hacknyang-shared-foundation-1.1.0.tar.gz + .sha256, from the tag
  python3 tools/release.py --candidate [commit]    the same before there is a tag. VERSION at that commit must end in -rc.N

Refuses when VERSION differs from the tag, dist/ is not what src/ at that commit produces, or the installed copy does not check out.
The commit id is inside the archive, and in its file COMMIT:
  gunzip -c FILE | git get-tar-commit-id      Stdlib + git only."""
import hashlib
import io
import re
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def git(*a: str) -> bytes:
    return subprocess.run(["git", "-C", str(ROOT), *a], check=True, capture_output=True).stdout


def main() -> int:
    args = sys.argv[1:]
    if args[:1] == ["--candidate"] and len(args) <= 2:
        tag = args[1] if len(args) == 2 else "HEAD"
        version = git("show", f"{tag}:VERSION").decode().strip()
        if not re.fullmatch(r"\d+\.\d+\.\d+-rc\.\d+", version):
            print(f"VERSION at {tag} is {version}: not a release candidate")
            return 1
    elif len(args) == 1 and args[0].startswith("v"):
        tag, version = args[0], args[0][1:]
    else:
        print(__doc__)
        return 2
    commit = git("rev-parse", f"{tag}^{{commit}}").decode().strip()
    name = f"hacknyang-shared-foundation-{version}"
    tar = git("archive", "--format=tar", f"--prefix={name}/", commit)
    with tempfile.TemporaryDirectory() as d:
        with tarfile.open(fileobj=io.BytesIO(tar)) as t:
            t.extractall(d)                                  # our own commit
        top = Path(d) / name
        if (top / "VERSION").read_text().strip() != version:
            print(f"VERSION at {tag} is not {version}")
            return 1
        copy = str(Path(d) / "product/hn")
        for cmd in (["tools/build.py", "--check"], ["-m", "unittest", "-q", "tests.test_static", "tests.test_vendor"], ["tools/vendor.py", copy], ["tools/vendor.py", copy, "--check"]):
            r = subprocess.run([sys.executable, "-B", *cmd], cwd=top, capture_output=True, text=True)
            if r.returncode:
                print(r.stdout + r.stderr)
                return 1
    gz = subprocess.run(["gzip", "-n", "-9"], input=tar, capture_output=True, check=True).stdout
    out = ROOT / "release"
    out.mkdir(exist_ok=True)
    (out / f"{name}.tar.gz").write_bytes(gz)
    (out / f"{name}.tar.gz.sha256").write_text(f"{hashlib.sha256(gz).hexdigest()}  {name}.tar.gz\n")
    print(f"{tag} = {commit}\nrelease/{name}.tar.gz  {len(gz) // 1024} KB\nsha256 {hashlib.sha256(gz).hexdigest()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

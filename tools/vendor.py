#!/usr/bin/env python3
"""Copy the foundation into a product, update that copy, or check it. A product's own files are never touched.

  python3 tools/vendor.py /path/product/static/hn             dist/ fonts/ LICENSE NOTICE + hn-foundation.lock.json
      --fonts full|subset|none     full: one 2 MB file (as in 1.0.0) · subset: 92 small parts, the browser takes what a page needs · none (= --no-fonts)
      --only dist/hn-tokens.css,dist/tokens.json      just these files; "all" goes back to everything
      --dry-run                    say what would change, change nothing
  python3 tools/vendor.py /path/product/static/hn --check     0 untouched and this version · 1 edited, missing or not what was released · 3 untouched, another version

An update keeps the choices of the last time (--fonts, --only). It refuses to overwrite a vendored file that was edited by hand: the change
belongs in the product's CSS or in this repository. The package checks itself against its SHA256SUMS first. Stdlib only."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent.parent
LOCK = "hn-foundation.lock.json"
SUBSET, WHOLE = "fonts/pretendard-subset/", "fonts/PretendardVariable.woff2"


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def commit() -> str | None:
    """The commit these files are from: written into COMMIT by `git archive` (the release), asked from Git in a clone without changes."""
    written = (ROOT / "COMMIT").read_text().strip() if (ROOT / "COMMIT").exists() else ""
    if re.fullmatch(r"[0-9a-f]{40,64}", written):
        return written
    if not (ROOT / ".git").exists():
        return None
    git = lambda *a: subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True)
    head, changed = git("rev-parse", "HEAD"), git("status", "--porcelain", "--", "dist", "fonts", "VERSION", "LICENSE", "NOTICE")
    return head.stdout.strip() if head.returncode == 0 and changed.returncode == 0 and not changed.stdout else None


def released() -> dict[str, str]:
    """Every file of the package that a product may get, with the sum it was released with."""
    out = {f"{d}/{name}": digest for d in ("dist", "fonts") for digest, name in (line.split("  ", 1) for line in (ROOT / d / "SHA256SUMS").read_text().splitlines())}
    bad = [f for f, digest in out.items() if not (ROOT / f).is_file() or sha(ROOT / f) != digest]
    if bad:
        raise SystemExit("this copy of the foundation is damaged, nothing was copied:\n  " + "\n  ".join(bad))
    return out | {f: sha(ROOT / f) for f in ("dist/SHA256SUMS", "LICENSE", "NOTICE")}


def inside(to: Path, names: list[str]) -> None:
    """Names come from a file in the product: none may lead out of the folder, not even through a link."""
    for n in names:
        if PurePosixPath(n).is_absolute() or ".." in PurePosixPath(n).parts or not (to / n).parent.resolve().is_relative_to(to):
            raise SystemExit(f"{LOCK} names a file outside its folder, nothing was changed: {n}")


def wanted(all_files: dict[str, str], fonts: str, only: list[str] | None) -> dict[str, str]:
    if only:
        unknown = [f for f in only if f not in all_files]
        if unknown:
            raise SystemExit("not in this package: " + ", ".join(unknown))
    def take(f: str) -> bool:
        if f.startswith("fonts/"):
            return (only is not None and f in only) or fonts != "none" and f != (WHOLE if fonts == "subset" else None) and (fonts == "subset" or not f.startswith(SUBSET))
        return only is None or f in only or f in ("LICENSE", "NOTICE")
    return {f: digest for f, digest in all_files.items() if take(f)}


def main() -> int:
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("target")
    a.add_argument("--fonts", choices=["full", "subset", "none"])
    a.add_argument("--no-fonts", dest="fonts", action="store_const", const="none")
    a.add_argument("--only")
    a.add_argument("--dry-run", action="store_true")
    a.add_argument("--check", action="store_true")
    o = a.parse_args()
    if o.only is not None and not o.only.strip(" ,"):
        a.error("--only needs the names of files, or: all")          # an empty shell variable must not mean: remove everything
    to, version, all_files = Path(o.target).resolve(), (ROOT / "VERSION").read_text().strip(), released()
    if to == ROOT or ROOT in to.parents:
        print("the target must be in the product, not in this repository")
        return 2
    try:
        lock = json.loads((to / LOCK).read_text()) if (to / LOCK).exists() else None
        old, _ = ({}, "") if lock is None else (dict(lock["files"]), lock["version"].strip())
    except (ValueError, KeyError, TypeError, AttributeError):
        print(f"{to / LOCK} cannot be read. Take it back from the product's Git; nothing was changed")
        return 1
    inside(to, list(old))
    gone = [f for f in old if not (to / f).exists()]
    if o.check:
        if not lock:
            print("no " + LOCK)
            return 1
        same = lock["version"] == version
        bad = [f"edited: {f}" for f, digest in old.items() if f not in gone and sha(to / f) != digest] + [f"missing: {f}" for f in gone]
        bad += [f"not what v{version} was released with: {f}" for f, digest in old.items() if same and all_files.get(f) != digest]
        print("\n".join(bad) or (f"v{version}: {len(old)} files unchanged" if same else f"{len(old)} files unchanged, but version {lock['version']}; this repository is {version}"))
        return 1 if bad else 0 if same else 3

    before = lock or {}
    fonts = o.fonts or before.get("fonts") or ("full" if not lock or any(f.startswith("fonts/") for f in old) else "none")          # 1.0.0 did not write the choice down
    only = before.get("only") if o.only is None else None if o.only == "all" else sorted(x.strip() for x in o.only.split(",") if x.strip())
    if o.only and not o.fonts:                      # a list of files brings no fonts; going back to everything brings them back
        fonts = "none" if only else "full" if before.get("only") else fonts
    new = wanted(all_files, fonts, only)
    edited = [f for f, digest in old.items() if f not in gone and sha(to / f) not in (digest, new.get(f))]          # an update that was cut off left new files: not edits
    if edited:
        print("edited by hand, not overwritten:", *edited, sep="\n  ")
        return 1
    clash = [f for f, digest in new.items() if f not in old and (to / f).exists() and sha(to / f) != digest]
    if clash:
        print("already there and not from this package, nothing copied:", *clash, sep="\n  ")
        return 1
    inside(to, list(new))
    copy = [f for f, digest in new.items() if not (to / f).exists() or sha(to / f) != digest]
    drop = [f for f in old if f not in new and f not in gone and f.startswith(("dist/", "fonts/"))]          # a lock that names a file of the product does not make it ours
    came = f"v{lock['version']} → " if lock else ""
    what = f"{came}v{version}: {len(new)} files in {to} ({len(copy)} written, {len(drop)} removed; fonts: {fonts}{', only: ' + ', '.join(only) if only else ''})"
    if o.dry_run:
        print("would be " + what, *[f"  + {f}" for f in copy], *[f"  - {f}" for f in drop], sep="\n")
        return 0
    temp = {f: (to / f).with_name((to / f).name + ".hn-new") for f in copy}
    try:                                    # everything is on the disk before the first file of the product's copy is replaced
        for f, t in temp.items():
            t.parent.mkdir(parents=True, exist_ok=True)
            t.unlink(missing_ok=True)       # left by a run that was killed, or a link that somebody put there
            shutil.copyfile(ROOT / f, t)
    except BaseException:                   # a full disk, Ctrl-C
        for t in temp.values():
            t.unlink(missing_ok=True)
        raise
    for f, t in temp.items():
        os.replace(t, to / f)
    for f in drop:
        (to / f).unlink()
    t = to / (LOCK + ".hn-new")
    t.unlink(missing_ok=True)
    t.write_text(json.dumps({"package": "hacknyang-shared-foundation", "version": version, "commit": commit(), "fonts": fonts, "only": only, "files": new}, indent=1) + "\n")
    os.replace(t, to / LOCK)
    print(what)
    if fonts != "full" and "dist/hn-fonts.css" in new:
        print("link " + (SUBSET + "hn-fonts-subset.css" if fonts == "subset" else "your own fonts") + ", not dist/hn-fonts.css: its font file is not in this copy")
    return 0


if __name__ == "__main__":
    sys.exit(main())

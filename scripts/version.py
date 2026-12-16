#!/usr/bin/env python3
"""Keep the version in step everywhere, and pull release notes from the changelog.

    python scripts/version.py check [--tag v0.1.0]   # CI: all versions agree (and match the tag)
    python scripts/version.py bump 0.2.0             # update every file + open a changelog section
    python scripts/version.py notes 0.1.0            # print that version's changelog section

The single source of truth is the VERSION file. Build numbers are not part of
the version: CI passes its run number as PERMITNEAR_BUILD, which shows up as
"0.1.0+build.42" in the CLI, the site footer and /api/health, and as the
"0.1.0-build.42" Docker tag.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION_FILE = ROOT / "VERSION"
PY_INIT = ROOT / "pipeline" / "src" / "permitnear" / "__init__.py"
PACKAGE_JSON = ROOT / "web" / "package.json"
PACKAGE_LOCK = ROOT / "web" / "package-lock.json"
CHANGELOG = ROOT / "CHANGELOG.md"
SEMVER = re.compile(r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?$")


def current() -> dict[str, str]:
    found = {"VERSION": VERSION_FILE.read_text().strip()}
    match = re.search(r'^__version__ = "([^"]+)"', PY_INIT.read_text(), re.M)
    found["pipeline"] = match.group(1) if match else "?"
    found["web/package.json"] = json.loads(PACKAGE_JSON.read_text())["version"]
    lock = json.loads(PACKAGE_LOCK.read_text())
    found["web/package-lock.json"] = lock["version"]
    found["web/package-lock.json (root package)"] = lock["packages"][""]["version"]
    return found


def check(tag: str | None) -> int:
    versions = current()
    expected = versions["VERSION"]
    ok = True
    for where, value in versions.items():
        mark = "ok " if value == expected else "BAD"
        ok &= value == expected
        print(f"{mark} {where}: {value}")
    if not SEMVER.match(expected):
        print(f"BAD VERSION {expected!r} is not semantic versioning")
        ok = False
    if tag is not None:
        if tag.removeprefix("refs/tags/") != f"v{expected}":
            print(f"BAD tag {tag} does not match v{expected}")
            ok = False
        else:
            print(f"ok  tag {tag}")
    if f"## [{expected}]" not in CHANGELOG.read_text():
        print(f"BAD CHANGELOG.md has no section for {expected}")
        ok = False
    return 0 if ok else 1


def bump(new: str) -> int:
    if not SEMVER.match(new):
        print(f"{new!r} is not semantic versioning (MAJOR.MINOR.PATCH)")
        return 1
    old = VERSION_FILE.read_text().strip()
    VERSION_FILE.write_text(new + "\n")
    PY_INIT.write_text(
        re.sub(r'^__version__ = "[^"]+"', f'__version__ = "{new}"', PY_INIT.read_text(), flags=re.M)
    )
    for path in (PACKAGE_JSON, PACKAGE_LOCK):
        data = json.loads(path.read_text())
        data["version"] = new
        if "packages" in data:
            data["packages"][""]["version"] = new
        path.write_text(json.dumps(data, indent="\t" if path == PACKAGE_JSON else 2) + "\n")
    text = CHANGELOG.read_text()
    heading = f"## [{new}] - {date.today().isoformat()}"
    if "## [Unreleased]" in text:
        text = text.replace("## [Unreleased]", f"## [Unreleased]\n\n{heading}", 1)
    text = re.sub(
        r"^\[Unreleased\]: (.+)/compare/v[^.]+\.[^.]+\.[^.]+\.\.\.HEAD$",
        lambda m: f"[Unreleased]: {m.group(1)}/compare/v{new}...HEAD\n"
        f"[{new}]: {m.group(1)}/compare/v{old}...v{new}",
        text,
        flags=re.M,
    )
    CHANGELOG.write_text(text)
    print(f"{old} -> {new}. Review CHANGELOG.md, commit, then tag v{new}.")
    return 0


def notes(version: str) -> int:
    text = CHANGELOG.read_text()
    match = re.search(rf"^## \[{re.escape(version)}\][^\n]*\n(.*?)(?=^## \[|^\[[^\]]+\]: |\Z)", text,
                      re.S | re.M)  # fmt: skip
    if not match:
        print(f"no changelog section for {version}", file=sys.stderr)
        return 1
    print(match.group(1).strip())
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("check")
    p.add_argument("--tag")
    p = sub.add_parser("bump")
    p.add_argument("version")
    p = sub.add_parser("notes")
    p.add_argument("version")
    args = parser.parse_args()
    if args.command == "check":
        return check(args.tag)
    if args.command == "bump":
        return bump(args.version)
    return notes(args.version)


if __name__ == "__main__":
    sys.exit(main())

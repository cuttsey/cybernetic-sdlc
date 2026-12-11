"""Small helpers: file loading, glob matching and content digests."""

from __future__ import annotations

import csv
import hashlib
import json
import re
import tomllib
from pathlib import Path

SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "reports"}


def load_toml(path) -> dict:
    with open(path, "rb") as handle:
        return tomllib.load(handle)


def load_json(path) -> dict:
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def write_json(path, data) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, sort_keys=True)
        handle.write("\n")


def read_series(path) -> list[tuple[str, float]]:
    """Read a two column CSV (date,value) into a list of (date, value)."""
    rows: list[tuple[str, float]] = []
    with open(path, newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if not row.get("date") or row.get("value") in (None, ""):
                continue
            rows.append((row["date"].strip(), float(row["value"])))
    rows.sort(key=lambda r: r[0])
    return rows


def glob_to_regex(pattern: str) -> re.Pattern:
    """Translate a path glob with ** support into a regular expression."""
    out: list[str] = []
    i = 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
            continue
        if pattern.startswith("**", i):
            out.append(".*")
            i += 2
            continue
        char = pattern[i]
        if char == "*":
            out.append("[^/]*")
        elif char == "?":
            out.append("[^/]")
        else:
            out.append(re.escape(char))
        i += 1
    return re.compile("^" + "".join(out) + "$")


def matches(path: str, patterns) -> bool:
    path = path.replace("\\", "/")
    if path.startswith("./"):
        path = path[2:]
    return any(glob_to_regex(p).match(path) for p in patterns)


def iter_files(root: Path):
    """Yield repository relative POSIX paths, skipping caches and VCS data."""
    root = Path(root)
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(root)
        if any(part in SKIP_DIRS for part in rel.parts) or path.suffix == ".pyc":
            continue
        yield rel.as_posix()


def digest_files(root: Path, patterns) -> str:
    """Return a SHA-256 digest over every file matching the patterns."""
    sha = hashlib.sha256()
    for rel in iter_files(root):
        if matches(rel, patterns):
            sha.update(rel.encode())
            sha.update(b"\0")
            sha.update((Path(root) / rel).read_bytes())
            sha.update(b"\0")
    return sha.hexdigest()


def sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

"""Connectors: how outside data about the customer reaches the repository, safely.

The agents call the firm's MCP servers (read-only, run by the data owners). They never write into raw/ or
data/readings/ by hand. They save what the server returned to a temporary file and run `steer ingest`, which

  * refuses a source that is not in connectors/registry.toml, or is only planned,
  * scans for personal data and blocks, or redacts with --redact, before anything is stored,
  * records the grade, privacy class, lawful basis and owner from the register, not from the agent,
  * lands the material through the same functions the people use, so hashes and the gates still apply.

The scanner is a floor. It catches common patterns. It does not replace the redaction done at the source.
"""

from __future__ import annotations

import csv
import datetime
import re
import shutil
import tempfile
from pathlib import Path

from . import grounding
from .util import load_toml, read_series

PATH = "connectors/registry.toml"
ACCESS = {"read_only"}
STATUS = {"live", "planned", "fixture"}
GRADES = {"observed", "recorded", "walked", "reported"}
CLASSES = {"transcripts", "interviews", "events", "voice-of-customer", "tickets", "complaints", "finance", "reviews", "crm", "replay"}
REQUIRED = ("name", "class", "mcp", "access", "grade", "privacy", "lawful_basis", "redact", "retention_days",
            "owner", "freshness_days", "cadence", "lands_as", "feeds", "status")


def load(repo) -> dict[str, dict]:
    path = repo.root / PATH
    if not path.exists():
        return {}
    return {s["id"]: s for s in load_toml(path).get("source", []) if "id" in s}


def validate(repo) -> tuple[list[str], list[str]]:
    errors, warnings = [], []
    path = repo.root / PATH
    if not path.exists():
        return errors, warnings
    seen = set()
    for s in load_toml(path).get("source", []):
        sid = s.get("id", "?")
        if sid in seen:
            errors.append(f"connector {sid}: duplicate id")
        seen.add(sid)
        for key in REQUIRED:
            if key not in s:
                errors.append(f"connector {sid}: missing '{key}'")
        if s.get("access") not in ACCESS:
            errors.append(f"connector {sid}: access must be read_only. Write access to a customer data source is never granted to an agent")
        if s.get("status") not in STATUS:
            errors.append(f"connector {sid}: status must be one of {sorted(STATUS)}")
        if s.get("class") not in CLASSES:
            errors.append(f"connector {sid}: class must be one of {sorted(CLASSES)}")
        if s.get("grade") not in GRADES:
            errors.append(f"connector {sid}: grade must be one of {sorted(GRADES)}")
        if s.get("privacy") not in grounding.PRIVACY:
            errors.append(f"connector {sid}: privacy must be one of {sorted(grounding.PRIVACY)}")
        if not str(s.get("owner", "")).startswith("human:"):
            errors.append(f"connector {sid}: the owner must be a person")
        if s.get("privacy") == "redacted" and not s.get("redact"):
            errors.append(f"connector {sid}: redacted material must list what is redacted")
        if not s.get("lawful_basis"):
            errors.append(f"connector {sid}: record the lawful basis")
        lands = str(s.get("lands_as", ""))
        if lands != "readings" and not (lands.startswith("raw:") and lands[4:] in grounding.KIND_GRADE):
            errors.append(f"connector {sid}: lands_as must be 'readings' or raw:<{'|'.join(grounding.KIND_GRADE)}>")
        elif lands.startswith("raw:") and grounding.KIND_GRADE[lands[4:]] != s.get("grade"):
            errors.append(f"connector {sid}: grade '{s.get('grade')}' does not match what a {lands[4:]} earns ({grounding.KIND_GRADE[lands[4:]]})")
        if isinstance(s.get("retention_days"), int) and s["retention_days"] > 2555:
            warnings.append(f"connector {sid}: retention over seven years needs a stated reason")
    return errors, warnings


# ---- personal-data scanner ----------------------------------------------------------------------------

def _luhn(digits: str) -> bool:
    total, alt = 0, False
    for ch in reversed(digits):
        d = int(ch)
        if alt:
            d = d * 2 - 9 if d * 2 > 9 else d * 2
        total += d
        alt = not alt
    return total % 10 == 0


PATTERNS = {
    "email address": (re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"), "[email]"),
    "UK mobile or landline number": (re.compile(r"(?<!\d)(?:\+44\s?\d{3,4}|0\d{3,4})[\s-]?\d{3}[\s-]?\d{3,4}(?!\d)"), "[phone]"),
    "National Insurance number": (re.compile(r"\b[A-CEGHJ-PR-TW-Z]{2}\s?\d{2}\s?\d{2}\s?\d{2}\s?[A-D]\b", re.I), "[ni-number]"),
    "sort code with account number": (re.compile(r"\b\d{2}-\d{2}-\d{2}\b[\s,/]*\d{8}\b"), "[bank-account]"),
    "sort code": (re.compile(r"\b\d{2}-\d{2}-\d{2}\b"), "[sort-code]"),
    "UK postcode": (re.compile(r"\b[A-Z]{1,2}\d[A-Z\d]?\s?\d[A-Z]{2}\b"), "[postcode]"),
}
CARD = re.compile(r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)")


def scan(text: str) -> list[tuple[str, int, str]]:
    """Return (kind, line number, the match shortened) for every likely piece of personal data."""
    hits = []
    for n, line in enumerate(text.splitlines(), 1):
        for kind, (rx, _) in PATTERNS.items():
            for m in rx.finditer(line):
                hits.append((kind, n, m.group(0)))
        for m in CARD.finditer(line):
            digits = re.sub(r"\D", "", m.group(0))
            if 13 <= len(digits) <= 19 and _luhn(digits):
                hits.append(("payment card number", n, m.group(0)))
    return hits


def redact(text: str) -> str:
    def card(m):
        digits = re.sub(r"\D", "", m.group(0))
        return "[card]" if 13 <= len(digits) <= 19 and _luhn(digits) else m.group(0)
    text = CARD.sub(card, text)
    for kind in ("sort code with account number", "National Insurance number", "email address", "UK mobile or landline number", "sort code", "UK postcode"):
        rx, token = PATTERNS[kind]
        text = rx.sub(token, text)
    return text


def describe(hits: list[tuple[str, int, str]]) -> str:
    kinds: dict[str, int] = {}
    for k, _, _ in hits:
        kinds[k] = kinds.get(k, 0) + 1
    return ", ".join(f"{n} {k}" for k, n in sorted(kinds.items()))


# ---- ingest -------------------------------------------------------------------------------------------

def _source(repo, sid: str) -> dict:
    src = load(repo).get(sid)
    if not src:
        raise ValueError(f"'{sid}' is not in {PATH}. A new source needs the data owner's approval and an entry first")
    if src["status"] == "planned":
        raise ValueError(f"'{sid}' is planned, not connected. Its owner has to approve it and set the status to live")
    return src


def ingest_raw(repo, sid: str, file: Path, captured: str, by: str, consent_ref: str | None = None, do_redact: bool = False) -> str:
    src = _source(repo, sid)
    if not src["lands_as"].startswith("raw:"):
        raise ValueError(f"'{sid}' lands as readings; use `steer ingest readings`")
    if not file.exists():
        raise ValueError(f"{file} does not exist")
    if file.suffix.lower() not in grounding.TEXT_SUFFIXES:
        raise ValueError("ingest takes text files only (txt, md, csv, tsv, json, log, vtt, srt). Binary files go through `steer raw add` with a person's review")
    if not by.startswith(("agent:", "human:")):
        raise ValueError("--by must be agent:<name> or human:<name>")
    age = (datetime.date.fromisoformat(repo.as_of) - datetime.date.fromisoformat(captured)).days
    if age < 0:
        raise ValueError("captured is in the future")
    if src["privacy"] == "consented" and not consent_ref:
        raise ValueError(f"'{sid}' holds consented material: give --consent-ref, the reference of the consent record")
    text = file.read_text(encoding="utf-8", errors="replace")
    hits = scan(text)
    work = file
    tmp = None
    if hits and src["privacy"] != "consented":
        if not do_redact:
            raise ValueError(f"personal data found ({describe(hits)}). The register says '{sid}' is {src['privacy']}. Nothing was stored. "
                             f"Fix it at the source, or rerun with --redact to store a redacted copy")
        text = redact(text)
        if scan(text):
            raise ValueError("personal data remains after redaction. Nothing was stored")
        tmp = Path(tempfile.mkdtemp()) / file.name
        tmp.write_text(text, encoding="utf-8")
        work = tmp
    try:
        label = f"{sid}: {src['name']}" + (" (redacted by the ingest scanner)" if tmp else "")
        return grounding.add_raw(repo, src["lands_as"][4:], work, label, captured, src["privacy"], by, None, consent_ref)
    finally:
        if tmp:
            shutil.rmtree(tmp.parent, ignore_errors=True)


def ingest_readings(repo, sid: str, file: Path, series: str, by: str) -> tuple[int, int]:
    src = _source(repo, sid)
    if src["lands_as"] != "readings":
        raise ValueError(f"'{sid}' lands as {src['lands_as']}; use `steer ingest raw`")
    if not re.fullmatch(r"[a-z0-9_.-]+", series):
        raise ValueError("series must be lower case letters, digits, dot, dash or underscore")
    if not by.startswith(("agent:", "human:")):
        raise ValueError("--by must be agent:<name> or human:<name>")
    if not file.exists():
        raise ValueError(f"{file} does not exist")
    text = file.read_text(encoding="utf-8", errors="replace")
    hits = scan(text)
    if hits:
        raise ValueError(f"personal data found ({describe(hits)}). A readings series is aggregate numbers only. Nothing was stored")
    rows = list(csv.reader(text.splitlines()))
    if not rows or [c.strip() for c in rows[0]] != ["date", "value"]:
        raise ValueError("the file must be a CSV with exactly the header: date,value")
    new: dict[str, float] = {}
    for n, row in enumerate(rows[1:], 2):
        if len(row) != 2:
            raise ValueError(f"line {n}: expected two columns")
        try:
            d = datetime.date.fromisoformat(row[0].strip()).isoformat()
            v = float(row[1])
        except ValueError:
            raise ValueError(f"line {n}: needs an ISO date and a number")
        if v != v or v in (float("inf"), float("-inf")):
            raise ValueError(f"line {n}: not a finite number")
        if d > repo.as_of:
            raise ValueError(f"line {n}: {d} is after the as-of date")
        if d in new:
            raise ValueError(f"line {n}: {d} appears twice")
        new[d] = v
    if not new:
        raise ValueError("no rows")
    dest = repo.root / "data/readings" / f"{series}.csv"
    old = dict(read_series(dest)) if dest.exists() else {}
    clash = [d for d in new if d in old and abs(old[d] - new[d]) > 1e-9]
    if clash:
        raise ValueError(f"{len(clash)} date(s) already hold a different reading (first: {clash[0]}). A reading is never overwritten; a correction goes through a person")
    added = {d: v for d, v in new.items() if d not in old}
    merged = {**old, **added}
    dest.parent.mkdir(parents=True, exist_ok=True)
    with open(dest, "w", newline="", encoding="utf-8") as handle:
        w = csv.writer(handle, lineterminator="\n")
        w.writerow(["date", "value"])
        for d in sorted(merged):
            v = merged[d]
            w.writerow([d, int(v) if float(v).is_integer() else v])
    return len(added), len(new) - len(added)


# ---- freshness ----------------------------------------------------------------------------------------

def freshness(repo) -> list[dict]:
    """For each source: is the data it feeds as fresh as its owner promised?"""
    from . import goals
    tree = goals.load(repo)
    nodes = goals.nodes_by_id(tree) if tree else {}
    raw = grounding.items(repo)
    today = datetime.date.fromisoformat(repo.as_of)
    out = []
    for sid, s in load(repo).items():
        latest = None
        if s["lands_as"] == "readings":
            for nid in s["feeds"]:
                n = nodes.get(nid, {})
                if n.get("reading") and repo.exists(n["reading"]):
                    series = read_series(repo.path(n["reading"]))
                    if series:
                        d = series[-1][0]
                        latest = d if latest is None or d > latest else latest
        else:
            dates = [i["captured"] for i in raw.values() if str(i.get("source", "")).startswith(sid + ":")]
            latest = max(dates) if dates else None
        if s["status"] == "planned":
            verdict = "planned"
        elif latest is None:
            verdict = "no data yet"
        else:
            age = (today - datetime.date.fromisoformat(latest)).days
            verdict = "fresh" if age <= s["freshness_days"] else f"STALE by {age - s['freshness_days']} days"
        out.append({"id": sid, "status": s["status"], "grade": s["grade"], "privacy": s["privacy"], "latest": latest or "-", "verdict": verdict, "owner": s["owner"]})
    return out

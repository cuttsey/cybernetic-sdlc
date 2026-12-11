"""Authority: what an agent may change, and what only the owners may change."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from .util import matches


def scope_breaches(files, intent: dict, policy: dict) -> list[str]:
    """List the files that fall outside the agent's allowed scope."""
    intent_id = intent["id"]
    allow = [p.replace("{intent}", intent_id) for p in intent.get("scope", {}).get("allow", [])]
    protected = policy.get("protected", {}).get("paths", [])
    writable = policy.get("protected", {}).get("agent_writable", [])
    breaches = []
    for f in files:
        if matches(f, protected) and not matches(f, writable):
            breaches.append(f"{f}: protected standard, owners only")
        elif not matches(f, allow) and not matches(f, writable):
            breaches.append(f"{f}: outside the scope of {intent_id}")
    return breaches


def git_changed_files(root: Path, base: str) -> list[str]:
    merge_base = subprocess.run(
        ["git", "merge-base", base, "HEAD"], cwd=root, capture_output=True, text=True
    )
    ref = merge_base.stdout.strip() or base
    diff = subprocess.run(
        ["git", "diff", "--name-only", ref], cwd=root, capture_output=True, text=True, check=True
    )
    untracked = subprocess.run(
        ["git", "ls-files", "--others", "--exclude-standard"], cwd=root, capture_output=True, text=True, check=True
    )
    names = [n for n in diff.stdout.splitlines() + untracked.stdout.splitlines() if n]
    return sorted(set(names))


def guard(repo, stdin=None, stderr=None) -> int:
    """Claude Code PreToolUse hook: refuse edits to protected standards.

    Reads the hook payload as JSON on stdin. Exit code 2 blocks the tool call and
    shows the message on stderr to the agent.
    """
    stdin = stdin or sys.stdin
    stderr = stderr or sys.stderr
    try:
        payload = json.load(stdin)
    except json.JSONDecodeError:
        return 0
    tool_input = payload.get("tool_input", {}) or {}
    target = tool_input.get("file_path") or tool_input.get("path")
    if not target:
        return 0
    project = Path(payload.get("cwd") or repo.root).resolve()
    try:
        rel = Path(target).resolve().relative_to(project).as_posix()
    except ValueError:
        return 0
    policy = repo.policy()
    protected = policy.get("protected", {}).get("paths", [])
    writable = policy.get("protected", {}).get("agent_writable", [])
    if matches(rel, protected) and not matches(rel, writable):
        stderr.write(
            f"steer: {rel} is a protected standard. Agents may not edit it. "
            "Draft the proposal under intents/drafts/ and ask the owner to review it.\n"
        )
        return 2
    return 0

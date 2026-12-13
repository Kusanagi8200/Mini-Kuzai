#!/usr/bin/env python3
"""Static V84 permit-transition inspection; never grants scientific permission.

ABSENT is the only currently authorized repository state. Future transition
requires a separate, reviewed approval record and a committed exact permit.
This module does not import Torch or execute the model.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

PERMIT_PATH = "automation/science/authorizations/V84-execute.json"
APPROVAL_PATH = "reviews/v84-readonly-execution-authorization/APPROVAL-001.json"
PROTOCOL_PATH = "phases/MINI-KUZAI-PHASE-03-V84-FROZEN-MATCHED-FLIP-SET-PROTOCOL-002.md"
SOURCE_PATH = "tools/v84_matched_flip_set_control.py"
PROTOCOL_SHA = "52c6508be57bdc1f940cea04b8494681686705ea"
SOURCE_SHA = "caffaad634076f2a9868fe388f745969e0099a1c"
COMMAND = "AUTHORIZE-V84-READONLY-EXECUTION"
SCOPE = "READ_ONLY_FINAL_CHECKPOINT_VALIDATION"


def git(root: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(root), *args],
        check=True, text=True, capture_output=True, timeout=30,
    )
    return result.stdout.strip()


def trusted_json(path: Path) -> dict:
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size < 4096:
        raise ValueError("V84 approval evidence unsafe or absent")
    doc = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(doc, dict):
        raise ValueError("V84 authorization JSON must be an object")
    return doc


def committed_blob(root: Path, rel: str) -> str:
    path = root / rel
    if path.is_symlink() or not path.is_file():
        raise ValueError("V84 committed source missing or symlinked")
    git(root, "ls-files", "--error-unmatch", "--", rel)
    if git(root, "hash-object", "--", str(path)) != git(root, "rev-parse", f"HEAD:{rel}"):
        raise ValueError("V84 uncommitted or modified source")
    return git(root, "hash-object", "--", str(path))


def inspect(root: Path) -> str:
    """Return ABSENT or APPROVED_REVIEWED; raise on all other permit states."""
    permit_path = root / PERMIT_PATH
    approval_path = root / APPROVAL_PATH
    if permit_path.is_symlink() or approval_path.is_symlink():
        raise ValueError("V84 authorization symlink forbidden")
    if not permit_path.exists() and not approval_path.exists():
        return "ABSENT"
    if not permit_path.is_file() or not approval_path.is_file():
        raise ValueError("V84 partial authorization transition forbidden")
    if committed_blob(root, PROTOCOL_PATH) != PROTOCOL_SHA:
        raise ValueError("V84 protocol changed")
    if committed_blob(root, SOURCE_PATH) != SOURCE_SHA:
        raise ValueError("V84 scientific implementation changed")
    permit_blob = committed_blob(root, PERMIT_PATH)
    committed_blob(root, APPROVAL_PATH)

    permit = trusted_json(permit_path)
    if permit != {
        "schema_version": 1,
        "command": COMMAND,
        "step": "V84",
        "status": "APPROVED",
        "scope": SCOPE,
        "protocol_blob": PROTOCOL_SHA,
        "source_blob": SOURCE_SHA,
    }:
        raise ValueError("V84 committed permit content invalid")

    approval = trusted_json(approval_path)
    expected = {
        "schema_version": 1,
        "step": "V84",
        "status": "APPROVED",
        "authorization_command": COMMAND,
        "scope": SCOPE,
        "explicit_operator_authorization": True,
        "training_authorized": False,
        "blind_access_authorized": False,
        "checkpoint_write_authorized": False,
        "protocol_blob": PROTOCOL_SHA,
        "source_blob": SOURCE_SHA,
        "permit_blob": permit_blob,
    }
    if approval != expected:
        raise ValueError("V84 separate review authorization invalid")
    return "APPROVED_REVIEWED"

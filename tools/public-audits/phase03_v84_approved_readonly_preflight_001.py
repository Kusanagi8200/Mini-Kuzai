#!/usr/bin/env python3
"""Public numeric adapter for the approved V84 read-only preflight."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
PREFLIGHT = "tools/v84_approved_readonly_preflight.py"
PINS = {
    PREFLIGHT: "4c30ef3919b12e164bb9d04bb65d2665ab0bcd0a",
    "tools/public-audits/phase03_v84_cpu_readiness_001.py":
        "d5a78724b2ed2a9784940773459b64ca9df74c42",
}


def git(*args):
    return subprocess.run(
        ["git", "-C", str(ROOT), *args], check=True,
        capture_output=True, text=True, timeout=60,
    ).stdout.strip()


def main():
    for rel, expected in PINS.items():
        path = ROOT / rel
        if path.is_symlink() or not path.is_file():
            raise RuntimeError("Approved preflight dependency unavailable")
        if (git("hash-object", "--", str(path)) != expected
                or git("rev-parse", "HEAD:" + rel) != expected):
            raise RuntimeError("Approved preflight dependency pin mismatch")
    result = subprocess.run(
        [sys.executable, "-B", str(ROOT / PREFLIGHT)],
        cwd=ROOT, capture_output=True, text=True, timeout=600, check=True,
    )
    print(result.stdout.rstrip())
    print("SEMANTIC_VALIDATION_COMPLETE: 0")
    print("TRAINING_AUTHORIZED: 0")
    print("TRAINING_STARTED: 0")


if __name__ == "__main__":
    main()

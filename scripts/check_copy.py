#!/usr/bin/env python3
"""Scan project copy for AI slop and typographic punctuation."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

STYLE_TARGETS = [
    ROOT / "frontend" / "src",
    ROOT / "frontend" / "index.html",
    ROOT / "backend" / "app",
    ROOT / "README.md",
]

COPY_TARGETS = [
    ROOT / "frontend" / "src",
    ROOT / "frontend" / "index.html",
    ROOT / "README.md",
]

SKIP_DIRS = {"node_modules", "dist", ".venv", "__pycache__", ".git"}
SUFFIXES = {".tsx", ".ts", ".css", ".py", ".md", ".html"}

DASH_RE = re.compile(r"[\u2013\u2014]")
CURLY_RE = re.compile(r"[\u2018\u2019\u201c\u201d]")
BANNED_RE = re.compile(
    r"\b(?:additionally|crucial|delve|enhance|foster|landscape|pivotal|showcase|"
    r"testament|underscore|vibrant|seamless|effortless|robust|comprehensive|"
    r"leverage|utilize|unlock|elevate)\b",
    re.IGNORECASE,
)
CHATBOT_RE = re.compile(
    r"(?:hope this helps|let me know|feel free|happy to|great question|"
    r"of course|certainly)",
    re.IGNORECASE,
)


def iter_files(targets: list[Path]):
    for target in targets:
        if target.is_file():
            if target.suffix in SUFFIXES:
                yield target
            continue
        for path in target.rglob("*"):
            if not path.is_file() or path.suffix not in SUFFIXES:
                continue
            if any(part in SKIP_DIRS for part in path.parts):
                continue
            yield path


def scan(path: Path, patterns: list[tuple[str, re.Pattern[str]]]) -> list[str]:
    findings: list[str] = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except UnicodeDecodeError:
        return findings
    for number, line in enumerate(lines, start=1):
        for label, pattern in patterns:
            if pattern.search(line):
                findings.append(f"{path.relative_to(ROOT)}:{number}: {label}: {line.strip()}")
    return findings


def main() -> int:
    findings: list[str] = []
    for path in sorted(set(iter_files(STYLE_TARGETS))):
        findings.extend(scan(path, [("em or en dash", DASH_RE), ("curly quote", CURLY_RE)]))
    for path in sorted(set(iter_files(COPY_TARGETS))):
        findings.extend(
            scan(
                path,
                [
                    ("banned word", BANNED_RE),
                    ("chatbot phrase", CHATBOT_RE),
                ],
            )
        )

    if not findings:
        print("Copy check passed.")
        return 0

    for finding in findings:
        print(finding)
    print(f"\n{len(findings)} finding(s).")
    return 1


if __name__ == "__main__":
    sys.exit(main())

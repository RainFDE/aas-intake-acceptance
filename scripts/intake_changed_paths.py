"""Recognize bounded, generated-only files in otherwise catalog-only PRs.

Runs from trusted base code on NUL-delimited Git diff paths. Generated
documents are never trusted or executed and must be regenerated independently.
"""
import re
import sys

CATEGORY = re.compile(rb"docs/categories/[a-z0-9][a-z0-9-]*\.md\Z")
INDEX = re.compile(rb"evidence/index/(?:[0-9a-f]{2}|routes)\.json\Z")
MAX_PATHS = 2048
MAX_BYTES = 256 * 1024


def generated_only_delta(raw):
    if not isinstance(raw, bytes) or not raw or len(raw) > MAX_BYTES:
        return False
    if not raw.endswith(b"\0"):
        return False
    paths = raw[:-1].split(b"\0")
    if len(paths) > MAX_PATHS or len(paths) != len(set(paths)):
        return False
    if b"skills.json" not in paths:
        return False
    for path in paths:
        if path in (b"skills.json", b"README.md", b"evidence/revisions.json"):
            continue
        if CATEGORY.fullmatch(path) or INDEX.fullmatch(path):
            continue
        return False
    return True


def main():
    return 0 if generated_only_delta(sys.stdin.buffer.read(MAX_BYTES + 1)) else 1


if __name__ == "__main__":
    raise SystemExit(main())

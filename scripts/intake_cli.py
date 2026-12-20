"""Trusted maintainer CLI: inspect submitted catalog data without executing it."""
import argparse
import datetime
import json
import os
from pathlib import Path

from .catalog import github_json
from .contributor_intake import read_catalog
from .intake_pipeline import inspect_contribution


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "proposed", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--base-sha", required=True)
    parser.add_argument("--head-sha", required=True)
    parser.add_argument("--ancestor-sha")
    args = parser.parse_args()
    # Exclusive output creation avoids overwriting existing review artifacts.
    if args.output.exists():
        parser.error("Output already exists")
    try:
        report, candidate, revisions = inspect_contribution(
            read_catalog(args.base), read_catalog(args.proposed),
            base_sha=args.base_sha, head_sha=args.head_sha,
            observed_on=datetime.datetime.now(datetime.timezone.utc).date().isoformat(),
            request=github_json)
    except Exception as exc:
        report = {"status": "blocked", "error_type": type(exc).__name__,
                  "base_sha": args.base_sha, "head_sha": args.head_sha}
        candidate = revisions = None
    if args.ancestor_sha is not None:
        from .revision_source import checked_sha
        report["ancestor_sha"] = checked_sha(args.ancestor_sha)
    with os.fdopen(os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as stream:
        json.dump({"report": report, "candidate": candidate, "revisions": revisions},
                  stream, ensure_ascii=True, indent=2)
        stream.write("\n")
    return 0 if report["status"] == "human_review_required" else 1


if __name__ == "__main__":
    raise SystemExit(main())

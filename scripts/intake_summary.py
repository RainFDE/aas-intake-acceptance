"""Public-safe aggregate summary; full review remains local to maintainer."""
import json
import sys
from pathlib import Path
from .revision_source import checked_sha


def public_summary(bundle):
    report = bundle["report"]
    status = report.get("status")
    if status not in ("blocked", "human_review_required"):
        status = "blocked"
    reviews = report.get("reviews", [])
    return {
        "status": status,
        "base_sha": checked_sha(report["base_sha"]),
        "head_sha": checked_sha(report["head_sha"]),
        "skills_reviewed": sum(isinstance(r, dict) and "error_type" not in r for r in reviews),
        "review_errors": sum(isinstance(r, dict) and "error_type" in r for r in reviews),
        "warnings": len(report.get("warnings", [])),
        "runtime_verified": False,
        "publication_authorized": False,
    }


if __name__ == "__main__":
    print(json.dumps(public_summary(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))),
                     sort_keys=True))

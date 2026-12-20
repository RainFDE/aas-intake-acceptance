"""Bind explicit maintainer approval to exact report and candidate bytes."""
import hashlib
import json
from .revision_source import checked_sha


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=True,
                                     separators=(",", ":"), allow_nan=False).encode("ascii")).hexdigest()


def approval_payload(report, files):
    if report.get("status") != "human_review_required":
        raise ValueError("Report not eligible for approval")
    if not files:
        raise ValueError("Empty candidate")
    return {"base_sha": checked_sha(report["base_sha"]),
            "head_sha": checked_sha(report["head_sha"]),
            "report_sha256": digest(report), "candidate_sha256": digest(files)}


def verify_approval(approval, report, files):
    """Integrity check only; caller must authenticate the approving maintainer."""
    return approval == approval_payload(report, files)

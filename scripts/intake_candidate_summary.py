"""Expose only safe candidate preparation metadata, never raw submitted content."""
import json
import re
import sys
from pathlib import Path
from .intake_summary import public_summary
from .intake_approval import approval_payload


def candidate_summary(bundle):
    report, files = bundle["report"], bundle["files"]
    if report.get("status") != "human_review_required":
        raise ValueError("Incomplete inspection")
    if bundle["approval_payload"] != approval_payload(report, files):
        raise ValueError("Candidate integrity mismatch")
    digest = bundle["decision_digest"]
    if not isinstance(digest, str) or not re.fullmatch("[0-9a-f]{64}", digest):
        raise ValueError("Invalid decision digest")
    if bundle["route"] != "maintainer" or type(bundle["pr"]) is not int or bundle["pr"] < 1:
        raise ValueError("Invalid candidate route")
    return dict(public_summary(bundle), candidate_prepared=True,
                pr=bundle["pr"], route="maintainer",
                proposed_branch=f"maintainer/intake-{bundle['pr']}-{report['head_sha'][:12]}",
                preserve_original_pr=True, merge_authorized=False,
                candidate_file_count=len(files), decision_digest=digest,
                candidate_sha256=bundle["approval_payload"]["candidate_sha256"],
                report_sha256=bundle["approval_payload"]["report_sha256"],
                publication_authorized=False, candidate_ci_verified=False)


if __name__ == "__main__":
    print(json.dumps(candidate_summary(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))),
                     sort_keys=True))

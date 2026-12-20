"""Pure publication routing. No GitHub mutations or automatic merge."""
import re
from .revision_source import checked_sha, source_location


def publication_plan(*, pr_number, base_sha, head_sha, current_base_sha,
                     current_head_sha, fork_repository, fork_branch,
                     fork_write_authorized, owner_approved, report):
    if type(pr_number) is not int or pr_number < 1:
        raise ValueError("Invalid pull request number")
    for sha in (base_sha, head_sha, current_base_sha, current_head_sha):
        checked_sha(sha)
    repo, _ = source_location(fork_repository, "inventory")
    if (not isinstance(fork_branch, str) or not re.fullmatch(r"[A-Za-z0-9_./-]+", fork_branch)
            or any(p in ("", ".", "..") for p in fork_branch.split("/"))
            or ".." in fork_branch or fork_branch.endswith((".", ".lock"))):
        raise ValueError("Invalid fork branch")
    result = {"pr_number": pr_number, "base_sha": base_sha, "head_sha": head_sha,
              "merge_authorized": False, "send_contributor_message": False}
    if base_sha != current_base_sha or head_sha != current_head_sha:
        return dict(result, status="stale_reinspect")
    if report.get("base_sha") != base_sha or report.get("head_sha") != head_sha:
        return dict(result, status="report_identity_mismatch")
    if report.get("status") != "human_review_required" or owner_approved is not True:
        return dict(result, status="blocked_pending_review")
    if fork_write_authorized is True:
        return dict(result, status="fork_candidate", repository=repo,
                    branch=fork_branch, expected_sha=head_sha)
    return dict(result, status="maintainer_candidate",
                branch=f"maintainer/intake-{pr_number}-{head_sha[:12]}",
                parent_sha=head_sha, preserve_original_pr=True)

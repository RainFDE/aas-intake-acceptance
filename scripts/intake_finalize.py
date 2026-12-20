"""Explicit maintainer orchestration of generation, approval and publication."""
from .intake_approval import approval_payload, verify_approval
from .intake_generate import generate_candidate
from .intake_publication import publication_plan
from .intake_publish import publish_candidate
from .intake_identity import authenticate_owner


def prepare_candidate(report, candidate, metrics, previous_revisions,
                      new_revisions, evaluations, requirements):
    if report.get("status") != "human_review_required":
        raise ValueError("Inspection incomplete")
    expected = set(report["skill_ids"])
    observed = {r["skill_id"] for r in new_revisions["records"]}
    reviewed = {r["skill_id"] for r in report["reviews"] if "error_type" not in r}
    if expected != observed or expected != reviewed:
        raise ValueError("Incomplete candidate evidence")
    files = generate_candidate(candidate, metrics, previous_revisions,
                               new_revisions, evaluations, requirements)
    return files, approval_payload(report, files)


def publish_reviewed(report, files, approval, *, identity_request, repository, expected_owner,
                     pr_number, fork_repository, fork_branch,
                     fork_write_authorized, backend):
    if not authenticate_owner(identity_request, repository, expected_owner) or not verify_approval(approval, report, files):
        return {"status": "blocked_pending_review"}
    base, head = backend.current_pr_identities(pr_number)
    route = publication_plan(
        pr_number=pr_number, base_sha=report["base_sha"], head_sha=report["head_sha"],
        current_base_sha=base, current_head_sha=head, fork_repository=fork_repository,
        fork_branch=fork_branch, fork_write_authorized=fork_write_authorized,
        owner_approved=True, report=report)
    if route["status"] not in ("fork_candidate", "maintainer_candidate"):
        return route
    return publish_candidate(route, files, backend)


def publish_bound(report, files, decision, *, repository, expected_owner,
                  pr_number, route, identity_request, backend):
    """Production boundary: authenticate, bind live destination, then publish."""
    from .intake_bound_approval import bound_approval
    from .intake_github import live_metadata
    if not authenticate_owner(identity_request, repository, expected_owner):
        return {"status": "blocked_pending_review"}
    metadata = live_metadata(repository, pr_number, request=identity_request)
    if decision != bound_approval(report, files, repository, pr_number, metadata, route):
        return {"status": "blocked_pending_review"}
    return publish_reviewed(report, files, approval_payload(report, files),
        identity_request=identity_request, repository=repository,
        expected_owner=expected_owner, pr_number=pr_number,
        fork_repository=metadata["fork_repository"], fork_branch=metadata["fork_branch"],
        fork_write_authorized=route == "fork", backend=backend)

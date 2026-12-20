"""Bind a maintainer decision to a single live PR and publication destination."""
import re
from .intake_approval import approval_payload, digest
from .revision_source import source_location, checked_sha


def bound_approval(report, files, repository, number, metadata, route):
    return bind_payload(approval_payload(report, files), repository, number, metadata, route)


def bind_payload(payload, repository, number, metadata, route):
    """Bind a previously verified approval payload without transferring the raw report."""
    if set(payload) != {"base_sha", "head_sha", "report_sha256", "candidate_sha256"}:
        raise ValueError("Invalid approval payload")
    for key in ("report_sha256", "candidate_sha256"):
        if not isinstance(payload[key], str) or not re.fullmatch("[0-9a-f]{64}", payload[key]):
            raise ValueError("Invalid approval hash")
    repo, _ = source_location(repository, "metadata")
    fork, _ = source_location(metadata["fork_repository"], "metadata")
    if type(number) is not int or number < 1:
        raise ValueError("Invalid PR")
    if route not in ("fork", "maintainer"):
        raise ValueError("Invalid publication route")
    for key in ("base_sha", "head_sha"):
        if checked_sha(metadata[key]) != checked_sha(payload[key]):
            raise ValueError("Stale approval context")
    branch = metadata["fork_branch"]
    if not isinstance(branch, str) or not branch or any(ord(c) < 32 for c in branch):
        raise ValueError("Invalid fork branch")
    if route == "fork" and metadata.get("maintainer_can_modify") is not True:
        raise ValueError("Fork modification not authorized")
    return digest({"approval": payload, "repository": repo,
                   "pr": number, "fork": fork, "branch": branch, "route": route})

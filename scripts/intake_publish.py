"""Maintainer-only publication adapter with exact-ref compare-and-swap.

The injected backend must implement atomic expected-head updates and must
never force push. This module does not merge or send messages.
"""
from .revision_source import checked_sha
from .intake_changed_paths import generated_only_delta


def publish_candidate(route, files, backend):
    if route.get("status") not in ("fork_candidate", "maintainer_candidate"):
        raise ValueError("Publication not authorized")
    head = checked_sha(route["head_sha"])
    base = checked_sha(route["base_sha"])
    if backend.current_pr_identities(route["pr_number"]) != (base, head):
        return {"status": "stale_reinspect"}
    if not files or any(not isinstance(p, str) or not isinstance(v, str)
                        for p, v in files.items()):
        raise ValueError("Invalid candidate file map")
    if not generated_only_delta(b"\0".join(p.encode("utf-8") for p in files) + b"\0"):
        raise ValueError("Unexpected candidate output path")
    for path in files:
        if path not in ("skills.json", "README.md", "evidence/revisions.json") and not (
                path.startswith("docs/categories/") or path.startswith("evidence/index/")):
            raise ValueError("Unexpected candidate output")
        if any(part in ("", ".", "..") for part in path.split("/")) or "\\" in path:
            raise ValueError("Unsafe candidate output path")
    # Backend stages immutable objects without changing a ref.
    commit = checked_sha(backend.stage_commit(parent=head, files=files, base=base))
    if backend.current_pr_identities(route["pr_number"]) != (base, head):
        return {"status": "stale_reinspect"}
    if route["status"] == "fork_candidate":
        backend.compare_and_swap(repository=route["repository"], branch=route["branch"],
                                 expected=head, commit=commit)
    else:
        existing = backend.existing_candidate(branch=route["branch"], staged=commit, parent=head)
        if backend.current_pr_identities(route["pr_number"]) != (base, head):
            return {"status": "stale_reinspect"}
        if existing is not None:
            return {"status": "candidate_published", "commit": checked_sha(existing),
                    "reused": True, "merge_authorized": False}
        # Create-only lease still protects against concurrent creation.
        backend.create_branch(branch=route["branch"], commit=commit)
    return {"status": "candidate_published", "commit": commit,
            "merge_authorized": False}

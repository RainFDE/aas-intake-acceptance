"""Fail-closed reconciliation plan; never create, close or merge a PR implicitly."""
from .revision_source import checked_sha


def reconcile(original, alternatives, *, repository, number, approved_head, candidate_commit):
    checked_sha(approved_head)
    checked_sha(candidate_commit)
    if original.get("number") != number or original.get("state") != "open":
        return {"status": "blocked_original_not_open"}
    if original["head"]["sha"] != approved_head:
        return {"status": "stale_reinspect"}
    branch = "maintainer/intake-" + str(number) + "-" + approved_head[:12]
    family = "maintainer/intake-" + str(number) + "-"
    related = [pr for pr in alternatives
               if pr["head"]["repo"] is not None
               and pr["head"]["repo"]["full_name"].lower() == repository.lower()
               and pr["head"]["ref"].startswith(family)]
    if any(pr.get("merged_at") or (pr["state"] == "open" and pr["head"]["ref"] != branch)
           for pr in related):
        return {"status": "blocked_duplicate"}
    matches = [pr for pr in related
               if pr["head"]["repo"]["full_name"].lower() == repository.lower()
               and pr["head"]["ref"] == branch]
    if len(matches) > 1 or any(pr.get("merged_at") for pr in matches):
        return {"status": "blocked_duplicate"}
    if matches:
        pr = matches[0]
        if pr["state"] != "open" or pr["head"]["sha"] != candidate_commit:
            return {"status": "blocked_existing_alternative"}
        return {"status": "reuse_existing", "pr": pr["number"], "merge_authorized": False}
    return {"status": "manual_creation_required", "branch": branch,
            "original_pr": number, "candidate_commit": candidate_commit,
            "merge_authorized": False, "close_original": False}

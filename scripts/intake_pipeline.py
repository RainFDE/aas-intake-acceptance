"""Read-only orchestration for maintainer intake; no publication or merge."""
from .bounded_requests import BoundedRequests
from .intake_revisions import prepare_revisions
from .intake_inventory import inventory
from .intake_review import review_inventory, verified_blob
from .intake_license import license_candidates
from .intake_requirements import requirement_signals


MAX_INTAKE_REVIEW_BYTES = 16 * 1024 * 1024
MAX_INTAKE_ENTRIES = 16384


def inspect_contribution(base, proposed, *, base_sha, head_sha, observed_on,
                         request, request_budget=200, time_budget_seconds=120):
    transport = BoundedRequests(request, request_budget=request_budget,
                                time_budget_seconds=time_budget_seconds, retries=2)
    report, candidate, evidence = prepare_revisions(
        base, proposed, base_sha=base_sha, head_sha=head_sha,
        observed_on=observed_on, request=transport,
        request_budget=request_budget, time_budget_seconds=time_budget_seconds)
    report["reviews"] = []
    report["publication_authorized"] = False
    if report["status"] == "blocked":
        report.update(requests=transport.requests, retries=transport.retry_count,
                      pause_reason=transport.pause.reason if transport.pause else None)
        return report, candidate, evidence
    records = {r["skill_id"]: r for r in evidence["records"]}
    total_bytes = total_entries = 0
    for skill in candidate["skills"]:
        if skill["id"] not in records:
            continue
        record = records[skill["id"]]
        source = skill["source"]
        repo = source["repository"]
        try:
            files = inventory(repo, record["directory_tree"], transport)
            total_entries += len(files)
            total_bytes += sum(f["size"] for f in files)
            if total_entries > MAX_INTAKE_ENTRIES or total_bytes > MAX_INTAKE_REVIEW_BYTES:
                raise ValueError("Aggregate intake inventory budget exceeded")
            manifest = next(f for f in files if f["path"] == "SKILL.md")
            if manifest["blob"] != record["manifest_blob"]:
                raise ValueError("Manifest inventory mismatch")
            static = review_inventory(repo, files, transport)
            licenses = license_candidates(source, transport)
            raw = verified_blob(repo, manifest["blob"], transport)
            requirements = requirement_signals(
                raw.decode("utf-8"), source_path=source["skill_path"] + "/SKILL.md",
                source_blob=manifest["blob"])
            report["reviews"].append({"skill_id": skill["id"], "inventory": files,
                                      "static": static, "licenses": licenses,
                                      "requirements": requirements})
            if licenses["status"] == "license_unknown" or any(
                    f["status"] != "static_review" for f in static["files"]):
                report["status"] = "blocked"
        except Exception as exc:
            # Never include untrusted exception text or silently accept a partial scan.
            report["reviews"].append({"skill_id": skill["id"],
                                      "error_type": type(exc).__name__})
            report["status"] = "blocked"
            break
    if report["status"] != "blocked":
        report["status"] = "human_review_required"
    report["inventory_entries"] = total_entries
    report["inventory_bytes"] = total_bytes
    report["requests"] = transport.requests
    report["retries"] = transport.retry_count
    report["pause_reason"] = transport.pause.reason if transport.pause else None
    return report, candidate, evidence

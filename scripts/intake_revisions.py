"""Collect exact revision evidence for an add-only intake plan.

No writes, upstream execution, or automatic acceptance. The caller supplies
trusted base data and a bounded GitHub request transport.
"""
from copy import deepcopy

from .collect_revisions import collect
from .contributor_intake import plan


def prepare_revisions(base, proposed, *, base_sha, head_sha, observed_on,
                      request, reviewed_records=(), request_budget=100,
                      time_budget_seconds=60):
    intake = plan(base, proposed, base_sha=base_sha, head_sha=head_sha,
                  observed_on=observed_on)
    selected_ids = set(intake["skill_ids"])
    candidate = deepcopy(proposed)
    selected = [s for s in candidate["skills"] if s["id"] in selected_ids]
    accounting = {}
    evidence, failures = collect(
        selected, request, observed_on, reviewed_records=reviewed_records,
        request_budget=request_budget, time_budget_seconds=time_budget_seconds,
        report=accounting)
    intake["collection"] = accounting
    intake["status"] = "revision_review_required" if accounting["complete"] and not accounting["reused"] else "blocked"
    # Only fresh observations justify replacing a contributor's date.
    observed = {r["skill_id"] for r in evidence["records"]}
    for skill in selected:
        if skill["id"] in observed:
            skill["source"]["verified_on"] = observed_on
    # A reused revision does not establish a new observation date.
    unresolved = [w for w in intake["warnings"] if w["skill_id"] not in observed]
    if unresolved:
        intake["status"] = "blocked"
    intake["unresolved_warnings"] = unresolved
    intake["failures"] = failures
    return intake, candidate, evidence

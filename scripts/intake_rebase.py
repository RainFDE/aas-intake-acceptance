"""Reconcile add-only submissions onto current trusted catalog data."""
from copy import deepcopy
from .contributor_intake import indexed, plan


def reconcile_catalog(ancestor, submitted, current, *, ancestor_sha, current_sha,
                      head_sha, observed_on):
    """Preserve current records; reject conflicting additions, never merge edits."""
    original = plan(ancestor, submitted, base_sha=ancestor_sha,
                    head_sha=head_sha, observed_on=observed_on)
    candidate = deepcopy(current)
    if set(ancestor) != set(current):
        raise ValueError("Catalog shape changed; manual migration required")
    for collection, key in (("sources", "repository"), ("skills", "id")):
        old = indexed(ancestor[collection], key)
        incoming = indexed(submitted[collection], key)
        live = indexed(current[collection], key)
        for identity in sorted(incoming.keys() - old.keys()):
            if identity in live:
                if collection == "sources" and live[identity] == incoming[identity]:
                    continue
                raise ValueError("Concurrent catalog identity conflict")
            candidate[collection].append(deepcopy(incoming[identity]))
    live_sources = indexed(candidate["sources"], "repository")
    old_sources = indexed(ancestor["sources"], "repository")
    for skill in candidate["skills"]:
        if skill["id"] in original["skill_ids"]:
            repository = skill["source"]["repository"]
            if repository not in live_sources:
                raise ValueError("Referenced source removed")
            if repository in old_sources and live_sources[repository] != old_sources[repository]:
                raise ValueError("Referenced source changed; review required")
    delta = plan(current, candidate, base_sha=current_sha,
                 head_sha=head_sha, observed_on=observed_on)
    if delta["skill_ids"] != original["skill_ids"]:
        raise ValueError("Reconciled contribution identity mismatch")
    return candidate

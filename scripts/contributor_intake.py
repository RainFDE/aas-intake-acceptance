"""Offline, add-only contribution intake boundary. Never executes submitted code."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
from pathlib import Path

SHA = re.compile(r"[0-9a-f]{40}")
MAX_BYTES = 16 * 1024 * 1024


def read_catalog(path):
    with Path(path).open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    return parse_catalog(raw)


def parse_catalog(raw):
    if len(raw) > MAX_BYTES:
        raise ValueError("Catalog exceeds intake byte budget")
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate JSON key")
            result[key] = value
        return result
    def reject_constant(value):
        raise ValueError("Nonstandard JSON constant")
    return json.loads(raw, object_pairs_hook=unique, parse_constant=reject_constant)


def indexed(rows, key):
    result = {}
    for row in rows:
        identity = row[key]
        if not isinstance(identity, str) or not identity or identity in result:
            raise ValueError("Invalid or duplicate identity")
        result[identity] = row
    return result


def plan(base, proposed, *, base_sha, head_sha, observed_on):
    """Return only a plan; source verification and publishing are separate gates."""
    if not all(isinstance(s, str) and SHA.fullmatch(s) for s in (base_sha, head_sha)):
        raise ValueError("Exact Git identities required")
    if base_sha == head_sha:
        raise ValueError("Distinct base and head required")
    date = dt.date.fromisoformat(observed_on)
    if date.isoformat() != observed_on:
        raise ValueError("Canonical observation date required")
    if set(base) != set(proposed):
        raise ValueError("Catalog root shape changed")
    for key in base:
        if key not in {"skills", "sources"} and base[key] != proposed[key]:
            raise ValueError("Non-intake catalog change")
    additions = {}
    for collection, key in (("skills", "id"), ("sources", "repository")):
        old = indexed(base[collection], key)
        new = indexed(proposed[collection], key)
        if any(new.get(k) != v for k, v in old.items()):
            raise ValueError("Existing records changed or removed")
        additions[collection] = [new[k] for k in sorted(new.keys() - old.keys())]
    if not additions["skills"]:
        raise ValueError("No new skills")
    used = {s["source"]["repository"] for s in additions["skills"]}
    if any(s["repository"] not in used for s in additions["sources"]):
        raise ValueError("Unreferenced new source")
    warnings = []
    for skill in additions["skills"]:
        source = skill["source"]
        try:
            submitted = dt.date.fromisoformat(source["verified_on"])
            if submitted.isoformat() != source["verified_on"] or submitted > date:
                raise ValueError("Invalid date")
        except (ValueError, TypeError, KeyError):
            warnings.append({"skill_id": skill["id"], "code": "verification_date_requires_observation"})
    return {"schema_version": "0.1.0", "base_sha": base_sha, "head_sha": head_sha,
            "observed_on": observed_on, "status": "source_verification_required",
            "skill_ids": [s["id"] for s in additions["skills"]],
            "new_source_count": len(additions["sources"]), "warnings": warnings}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True, type=Path)
    parser.add_argument("--proposed", required=True, type=Path)
    parser.add_argument("--base-sha", required=True)
    parser.add_argument("--head-sha", required=True)
    args = parser.parse_args()
    try:
        report = plan(read_catalog(args.base), read_catalog(args.proposed),
                      base_sha=args.base_sha, head_sha=args.head_sha,
                      observed_on=dt.datetime.now(dt.timezone.utc).date().isoformat())
    except (ValueError, KeyError, TypeError, OSError, RecursionError):
        parser.exit(1, "Intake rejected: invalid or non-additive catalog input.\n")
    print(json.dumps(report, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

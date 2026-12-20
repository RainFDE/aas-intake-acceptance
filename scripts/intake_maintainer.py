"""Prepare an approval bundle locally; never publish implicitly."""
import argparse
from copy import deepcopy
import json
import subprocess
import os
from pathlib import Path
from .intake_finalize import prepare_candidate
from .intake_github import live_metadata
from .intake_git_reconcile import reconcile_git
from .intake_bound_approval import bound_approval
from .contributor_intake import plan
from .review_public_evidence import review_text


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", required=True)
    parser.add_argument("--pr", type=int, required=True)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--base-directory", type=Path, required=True)
    parser.add_argument("--route", choices=("fork", "maintainer", "auto"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    def load(path):
        return json.loads(path.read_text(encoding="utf-8"))
    bundle = load(args.bundle)
    report = bundle["report"]
    metadata = live_metadata(args.repository, args.pr)
    if any(report[key] != metadata[key] for key in ("base_sha", "head_sha")):
        parser.error("Stale inspection")
    root = args.base_directory.resolve()
    def git_load(sha, path):
        raw = subprocess.run(["git", "show", sha + ":" + path],
                             cwd=root, capture_output=True, check=True, timeout=30).stdout
        if len(raw) > 32 * 1024 * 1024:
            raise ValueError("Base registry exceeds size limit")
        return json.loads(raw)
    def base_load(path):
        return git_load(metadata["base_sha"], path)
    ancestor, base_catalog, submitted = reconcile_git(
        root, metadata["base_sha"], metadata["head_sha"], report["observed_on"])
    if report.get("ancestor_sha") != ancestor:
        parser.error("Inspection common ancestor mismatch")
    delta = plan(base_catalog, submitted, base_sha=metadata["base_sha"],
                 head_sha=metadata["head_sha"], observed_on=report["observed_on"])
    if delta["skill_ids"] != report["skill_ids"]:
        parser.error("Inspection does not match submitted catalog")
    candidate_delta = plan(base_catalog, bundle["candidate"], base_sha=metadata["base_sha"],
                           head_sha=metadata["head_sha"], observed_on=report["observed_on"])
    if candidate_delta["skill_ids"] != delta["skill_ids"]:
        parser.error("Candidate does not match submitted skill identities")
    expected = deepcopy(submitted)
    observed = {record["skill_id"] for record in bundle["revisions"]["records"]}
    if observed != set(delta["skill_ids"]):
        parser.error("Incomplete revision evidence")
    for skill in expected["skills"]:
        if skill["id"] in observed:
            skill["source"]["verified_on"] = report["observed_on"]
    if expected != bundle["candidate"]:
        parser.error("Candidate contains changes beyond observed verification dates")
    # Schema validation is mandatory for maintainers, not catalog consumers.
    from jsonschema import validators
    schema = base_load("catalog.schema.json")
    validator = validators.validator_for(schema)
    validator.check_schema(schema)
    if not validator(schema).is_valid(bundle["candidate"]):
        parser.error("Candidate catalog schema validation failed")
    files, approval = prepare_candidate(report, bundle["candidate"],
        base_load("metrics.json"), base_load("evidence/revisions.json"),
        bundle["revisions"], base_load("evidence/evaluations.json"),
        base_load("evidence/requirements.json"))
    # Scan newly submitted metadata, not unrelated historical records.
    new_ids = set(delta["skill_ids"])
    old_sources = {source["repository"] for source in base_catalog["sources"]}
    additions = {"skills": [skill for skill in expected["skills"] if skill["id"] in new_ids],
                 "sources": [source for source in expected["sources"]
                             if source["repository"] not in old_sources]}
    if review_text(json.dumps(additions, ensure_ascii=True), require_json=True):
        parser.error("New catalog metadata requires security remediation")
    # A fork permission flag is not proof that the publishing credential can write.
    # Read-only automation therefore prepares the safe maintainer fallback.
    route = "maintainer" if args.route == "auto" else args.route
    decision = bound_approval(report, files, args.repository, args.pr, metadata, route)
    if live_metadata(args.repository, args.pr) != metadata:
        parser.error("Publication context changed during preparation")
    with os.fdopen(os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as stream:
        json.dump({"report": report, "files": files, "approval_payload": approval,
                   "repository": args.repository, "pr": args.pr,
                   "route": route, "decision_digest": decision}, stream, ensure_ascii=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

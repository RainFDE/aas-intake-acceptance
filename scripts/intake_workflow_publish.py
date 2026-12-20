"""Owner-dispatched publication with a bounded, approved registry-only handoff."""
import argparse
import json
import os
import re
import subprocess
from pathlib import Path

from .intake_approval import approval_payload, digest
from .intake_bound_approval import bind_payload
from .intake_github import live_metadata
from .intake_git_reconcile import reconcile_git
from .contributor_intake import plan
from .intake_publication import publication_plan
from .intake_publish import publish_candidate
from .revision_source import checked_sha, source_location

REPO = "mertgedik35/awesome-agent-skills"
OWNER = "mertgedik35"
MAX_HANDOFF = 64 * 1024


def owner_context(env):
    """Only trusted main workflow_dispatch, including owner-only reruns."""
    return (env.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
            and env.get("GITHUB_REF") == "refs/heads/main"
            and env.get("GITHUB_REPOSITORY", "").casefold() == REPO
            and env.get("GITHUB_ACTOR", "").casefold() == OWNER
            and env.get("GITHUB_TRIGGERING_ACTOR", "").casefold() == OWNER)


def require_digest(value):
    if not isinstance(value, str) or not re.fullmatch("[0-9a-f]{64}", value):
        raise ValueError("Invalid explicit approval digest")
    return value


def registry_only(revisions):
    """Do not transfer arbitrary report fields or raw upstream content."""
    if set(revisions) != {"schema_version", "records"} or revisions["schema_version"] != "1.0.0":
        raise ValueError("Unexpected revision registry")
    if not isinstance(revisions["records"], list) or not revisions["records"]:
        raise ValueError("Empty revision registry")
    for record in revisions["records"]:
        if set(record) != {"skill_id", "commit", "manifest_blob", "directory_tree",
                           "declared_version", "observed_on", "source"}:
            raise ValueError("Unexpected revision fields")
        if set(record["source"]) != {"repository", "skill_path"} or record["declared_version"] is not None:
            raise ValueError("Unexpected source fields")
        source_location(record["source"]["repository"], record["source"]["skill_path"])
        for key in ("commit", "manifest_blob", "directory_tree"):
            checked_sha(record[key])
    return revisions


def make_handoff(inspection, bundle, approved, number, metadata):
    """Full reports and generated file maps stay on the read-only runner."""
    require_digest(approved)
    if (bundle["repository"].casefold() != REPO or bundle["pr"] != number
            or bundle["route"] != "maintainer"
            or inspection["report"] != bundle["report"]):
        raise ValueError("Unexpected preparation context")
    report = bundle["report"]
    payload = approval_payload(report, bundle["files"])
    if payload != bundle["approval_payload"] or approved != bundle["decision_digest"]:
        raise ValueError("Reviewed digest changed; inspect the new receipt")
    if bind_payload(payload, REPO, number, metadata, "maintainer") != approved:
        raise ValueError("Live approval context changed")
    transfer = {"pr": number, "payload": payload, "ancestor_sha": checked_sha(report["ancestor_sha"]),
                "observed_on": report["observed_on"], "revisions": registry_only(inspection["revisions"])}
    encoded = json.dumps(transfer, ensure_ascii=True, separators=(",", ":"), allow_nan=False)
    if len(encoded.encode("ascii")) > MAX_HANDOFF:
        raise ValueError("Approved registry handoff exceeds budget")
    return encoded


def check_transfer(raw, approved, number, metadata):
    require_digest(approved)
    if not isinstance(raw, str) or len(raw.encode("utf-8")) > MAX_HANDOFF:
        raise ValueError("Invalid registry handoff size")
    transfer = json.loads(raw)
    if set(transfer) != {"pr", "payload", "ancestor_sha", "observed_on", "revisions"}:
        raise ValueError("Unexpected handoff fields")
    if type(transfer["pr"]) is not int or transfer["pr"] != number:
        raise ValueError("Unexpected PR handoff")
    if bind_payload(transfer["payload"], REPO, number, metadata, "maintainer") != approved:
        raise ValueError("Stale or unauthorized handoff")
    registry_only(transfer["revisions"])
    return transfer


def publish_verified(transfer, approved, number, metadata, files, backend):
    payload = transfer["payload"]
    if bind_payload(payload, REPO, number, metadata, "maintainer") != require_digest(approved):
        raise ValueError("Publication context changed")
    if digest(files) != payload["candidate_sha256"]:
        raise ValueError("Reconstructed candidate differs from approved content")
    base, head = backend.current_pr_identities(number)
    route = publication_plan(pr_number=number, base_sha=payload["base_sha"],
        head_sha=payload["head_sha"], current_base_sha=base, current_head_sha=head,
        fork_repository=metadata["fork_repository"], fork_branch=metadata["fork_branch"],
        fork_write_authorized=False, owner_approved=True,
        report={"status": "human_review_required", "base_sha": payload["base_sha"],
                "head_sha": payload["head_sha"]})
    if route["status"] != "maintainer_candidate":
        return route
    return publish_candidate(route, files, backend)


def reconstruct(root, transfer, generate=None):
    """No upstream network queries or source-code checkout in the writer."""
    if generate is None:
        from .intake_generate import generate_candidate as generate
    payload = transfer["payload"]
    base, head = payload["base_sha"], payload["head_sha"]
    date = transfer["observed_on"]
    ancestor, current, candidate = reconcile_git(root, base, head, date)
    if ancestor != transfer["ancestor_sha"]:
        raise ValueError("Common ancestor changed")
    delta = plan(current, candidate, base_sha=base, head_sha=head, observed_on=date)
    revisions = transfer["revisions"]
    observed = [record["skill_id"] for record in revisions["records"]]
    if len(observed) != len(set(observed)) or set(observed) != set(delta["skill_ids"]):
        raise ValueError("Incomplete revision handoff")
    for skill in candidate["skills"]:
        if skill["id"] in observed:
            skill["source"]["verified_on"] = date

    def load(path):
        raw = subprocess.run(["git", "--no-replace-objects", "show", base + ":" + path],
                             cwd=root, check=True, capture_output=True, timeout=30).stdout
        if len(raw) > 32 * 1024 * 1024:
            raise ValueError("Base registry exceeds limit")
        return json.loads(raw)
    return generate(candidate, load("metrics.json"), load("evidence/revisions.json"),
                              revisions, load("evidence/evaluations.json"),
                              load("evidence/requirements.json"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("handoff", "publish"))
    parser.add_argument("--checkout", type=Path, default=Path("."))
    args = parser.parse_args()
    if not owner_context(os.environ):
        parser.error("Explicit repository owner dispatch required")
    number = int(os.environ["PR_NUMBER"])
    if number < 1:
        parser.error("Invalid PR")
    approved = require_digest(os.environ["APPROVED_DIGEST"])
    metadata = live_metadata(REPO, number)
    if metadata["base_sha"] != os.environ["GITHUB_SHA"]:
        parser.error("Trusted main changed")
    if args.mode == "handoff":
        root = Path(os.environ["RUNNER_TEMP"])
        def load(name):
            return json.loads((root / name).read_text(encoding="utf-8"))
        encoded = make_handoff(load("intake.json"), load("approval.json"), approved, number, metadata)
        with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as stream:
            stream.write("registry=" + encoded + "\n")
        return 0

    from .intake_git_backend import GitBackend
    transfer = check_transfer(os.environ["APPROVED_REGISTRY"], approved, number, metadata)
    root = args.checkout.resolve()
    def git(*args):
        return subprocess.run(["git", "--no-replace-objects", *args], cwd=root,
                              check=True, capture_output=True, timeout=60).stdout.decode("ascii").strip()
    if git("rev-parse", "HEAD") != metadata["base_sha"]:
        parser.error("Unexpected checkout")
    git("fetch", "--no-tags", "--no-recurse-submodules", "origin", f"refs/pull/{number}/head")
    if git("rev-parse", "FETCH_HEAD") != metadata["head_sha"]:
        parser.error("Submitted head moved")
    files = reconstruct(root, transfer)
    def identities(pr):
        live = live_metadata(REPO, pr)
        # Recheck destination as well as exact commits immediately before writes.
        if live != metadata:
            raise ValueError("Publication context changed")
        return live["base_sha"], live["head_sha"]
    remote = "https://github.com/" + REPO + ".git"
    backend = GitBackend(root, identities, lambda _: remote, remote)
    result = publish_verified(transfer, approved, number, metadata, files, backend)
    print(json.dumps(dict(result, merge_authorized=False), sort_keys=True))
    return 0 if result["status"] == "candidate_published" else 1


if __name__ == "__main__":
    raise SystemExit(main())

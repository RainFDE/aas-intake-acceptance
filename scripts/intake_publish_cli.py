"""Explicit owner-only publication from a reviewed local approval bundle."""
import argparse
import json
from pathlib import Path
from .intake_finalize import publish_bound
from .intake_github import gh_request, live_metadata
from .intake_git_backend import GitBackend
from .revision_source import source_location


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", required=True, type=Path)
    parser.add_argument("--checkout", required=True, type=Path)
    parser.add_argument("--approve-digest", required=True)
    args = parser.parse_args()
    bundle = json.loads(args.bundle.read_text(encoding="utf-8"))
    repo, _ = source_location(bundle["repository"], "metadata")
    if repo != "mertgedik35/awesome-agent-skills":
        parser.error("Unexpected repository")
    if args.approve_digest != bundle["decision_digest"]:
        parser.error("Explicit approval digest mismatch")
    def identities(number):
        live = live_metadata(repo, number)
        return live["base_sha"], live["head_sha"]
    def remote(repository):
        normalized, _ = source_location(repository, "metadata")
        return "https://github.com/" + normalized + ".git"
    backend = GitBackend(args.checkout, identities, remote, remote(repo))
    result = publish_bound(bundle["report"], bundle["files"], args.approve_digest,
        repository=repo, expected_owner="MertGedik35", pr_number=bundle["pr"],
        route=bundle["route"], identity_request=gh_request, backend=backend)
    print(json.dumps({"status": result["status"], "commit": result.get("commit"),
                      "merge_authorized": False}))
    return 0 if result["status"] == "candidate_published" else 1


if __name__ == "__main__":
    raise SystemExit(main())

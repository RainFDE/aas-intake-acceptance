"""Read-only fallback reconciliation using live GitHub PR history."""
import argparse
import json
import subprocess
from .intake_github import gh_request
from .intake_identity import authenticate_owner
from .intake_reconcile import reconcile
from .revision_source import checked_sha

REPO = "mertgedik35/awesome-agent-skills"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pr", required=True, type=int)
    parser.add_argument("--approved-head", required=True)
    parser.add_argument("--candidate-commit", required=True)
    args = parser.parse_args()
    head = checked_sha(args.approved_head)
    candidate = checked_sha(args.candidate_commit)
    if args.pr < 1 or not authenticate_owner(gh_request, REPO, "MertGedik35"):
        parser.error("Owner authentication required")
    original = gh_request("/repos/" + REPO + "/pulls/" + str(args.pr))
    response = subprocess.run(["gh", "api", "--hostname", "github.com",
        "--method", "GET", "--paginate", "--slurp", "/repos/" + REPO + "/pulls",
        "-f", "state=all", "-f", "per_page=100"],
        capture_output=True, check=True, timeout=60)
    if len(response.stdout) > 8 * 1024 * 1024:
        raise ValueError("PR history exceeds limit")
    pages = json.loads(response.stdout)
    if not isinstance(pages, list) or any(not isinstance(p, list) for p in pages):
        raise ValueError("Incomplete PR history")
    # Refresh original state after history retrieval; no writes in this CLI.
    original = gh_request("/repos/" + REPO + "/pulls/" + str(args.pr))
    result = reconcile(original, [pr for page in pages for pr in page],
        repository=REPO, number=args.pr, approved_head=head, candidate_commit=candidate)
    print(json.dumps(result, ensure_ascii=True))
    return 0 if result["status"] in ("reuse_existing", "manual_creation_required") else 1


if __name__ == "__main__":
    raise SystemExit(main())

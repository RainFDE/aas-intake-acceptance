"""Read-only authenticated GitHub metadata for maintainer publication."""
import json
import subprocess
from .revision_source import checked_sha, source_location


def gh_request(path):
    if not isinstance(path, str) or not (path == "/user" or path.startswith("/repos/")) or any(c in path for c in "\r\n?#\\"):
        raise ValueError("Invalid metadata endpoint")
    result = subprocess.run(["gh", "api", "--hostname", "github.com", "--method", "GET", path],
                            check=True, capture_output=True, timeout=30)
    if len(result.stdout) > 4 * 1024 * 1024:
        raise ValueError("Metadata response too large")
    return json.loads(result.stdout)


def pr_metadata(repository, number, request=gh_request):
    repo, _ = source_location(repository, "metadata")
    if type(number) is not int or number < 1:
        raise ValueError("Invalid PR number")
    obj = request("/repos/" + repo + "/pulls/" + str(number))
    if obj.get("number") != number or obj.get("state") != "open":
        raise ValueError("PR not open")
    base, head = obj["base"], obj["head"]
    if base["repo"]["full_name"].lower() != repo or base["ref"] != "main":
        raise ValueError("Unexpected base")
    fork, _ = source_location(head["repo"]["full_name"], "metadata")
    return {"base_sha": checked_sha(base["sha"]), "head_sha": checked_sha(head["sha"]),
            "fork_repository": fork, "fork_branch": head["ref"],
            "maintainer_can_modify": obj.get("maintainer_can_modify") is True}


def current_main(repository, request=gh_request):
    repo, _ = source_location(repository, "metadata")
    ref = request("/repos/" + repo + "/git/ref/heads/main")
    if ref.get("ref") != "refs/heads/main" or ref["object"]["type"] != "commit":
        raise ValueError("Unexpected main ref")
    return checked_sha(ref["object"]["sha"])


def live_metadata(repository, number, request=gh_request):
    """Bind preparation and publication to the actual main ref, not PR base cache."""
    metadata = pr_metadata(repository, number, request=request)
    metadata["base_sha"] = current_main(repository, request=request)
    return metadata

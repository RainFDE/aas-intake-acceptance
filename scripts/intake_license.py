"""Collect license candidates from immutable Git trees without inferring legal terms."""
import re
from .revision_source import checked_sha, source_location
from .intake_review import verified_blob

LICENSE_NAME = re.compile(r"(?:licen[cs]e|copying|notice)(?:[._-].*)?", re.I)


def license_candidates(source, request):
    repo, path = source_location(source["repository"], source["skill_path"])
    commit = checked_sha(source["verified_commit_sha"])
    prefix = "/repos/" + repo
    obj = request(prefix + "/git/commits/" + commit)
    if obj.get("sha") != commit:
        raise ValueError("Commit identity mismatch")
    tree = checked_sha(obj["tree"]["sha"])
    records = []
    parts = path.split("/")
    for depth in range(len(parts) + 1):
        data = request(prefix + "/git/trees/" + tree)
        if data.get("sha") != tree or data.get("truncated"):
            raise ValueError("Incomplete license inventory")
        entries = data["tree"]
        for entry in entries:
            name = entry["path"]
            if not LICENSE_NAME.fullmatch(name):
                continue
            if entry["type"] != "blob" or entry["mode"] not in ("100644", "100755"):
                raise ValueError("Unsupported license object")
            blob = checked_sha(entry["sha"])
            raw = verified_blob(repo, blob, request)
            records.append({"path": "/".join(parts[:depth] + [name]),
                            "blob": blob, "size": len(raw),
                            "scope": "candidate", "status": "human_review_required"})
        if depth < len(parts):
            matches = [e for e in entries if e["path"] == parts[depth]]
            if len(matches) != 1 or matches[0]["type"] != "tree" or matches[0]["mode"] != "040000":
                raise ValueError("Invalid license ancestor")
            tree = checked_sha(matches[0]["sha"])
    return {"commit": commit, "candidates": sorted(records, key=lambda r: r["path"]),
            "status": "human_review_required" if records else "license_unknown"}

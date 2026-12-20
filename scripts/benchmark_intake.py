"""Offline concurrent intake benchmark; no network, publication or credentials."""
import base64
import hashlib
import json
import time
from concurrent.futures import ThreadPoolExecutor
from .intake_pipeline import inspect_contribution


def fixture(number):
    repo = f"example/sample-{number}"
    prefix = "/repos/" + repo + "/git/"
    manifest = b"---\nname: sample\ndescription: Sample skill\n---\nUse local text.\n"
    license_text = b"MIT License\n"
    def blob(raw):
        return hashlib.sha1(("blob %d\0" % len(raw)).encode() + raw).hexdigest()
    m, l = blob(manifest), blob(license_text)
    commit, root, tree = "c"*40, "d"*40, "e"*40
    def entry(path, sha, kind, mode, size=0):
        return dict(path=path, sha=sha, type=kind, mode=mode, size=size)
    entries = [entry("sample", tree, "tree", "040000")]
    blocked = number % 10 == 0
    if not blocked:
        entries.append(entry("LICENSE", l, "blob", "100644", len(license_text)))
    responses = {
        prefix+"commits/"+commit: dict(sha=commit, tree=dict(sha=root)),
        prefix+"trees/"+root: dict(sha=root, tree=entries, truncated=False),
        prefix+"trees/"+tree: dict(sha=tree, truncated=False,
            tree=[entry("SKILL.md", m, "blob", "100644", len(manifest))]),
    }
    for sha, raw in ((m, manifest), (l, license_text)):
        responses[prefix+"blobs/"+sha] = dict(sha=sha, size=len(raw),
            encoding="base64", content=base64.b64encode(raw).decode())
    base = dict(schema_version="1.0.0", skills=[], sources=[], categories=[], description="Test")
    proposed = dict(base, sources=[dict(repository=repo)], skills=[dict(id=repo+"@sample",
        source=dict(repository=repo, skill_path="sample", ref="main",
                    verified_commit_sha=commit, verified_blob_sha=m, verified_on="2026-01-01"))])
    calls = []
    def request(path):
        calls.append(path)
        return responses[path]
    report, candidate, evidence = inspect_contribution(base, proposed,
        base_sha="a"*40, head_sha=f"{number+1:040x}", observed_on="2026-01-01",
        request=request, request_budget=20)
    expected = "blocked" if blocked else "human_review_required"
    if report["status"] != expected or report["publication_authorized"]:
        raise AssertionError("Incorrect isolated intake result")
    if len(calls) > 20 or len(calls) != len(set(calls)):
        raise AssertionError("Request budget or cache regression")
    if not blocked and evidence["records"][0]["skill_id"] != repo+"@sample":
        raise AssertionError("Cross-submission evidence contamination")
    return expected, len(calls)


def benchmark(count=100, workers=16):
    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=workers) as executor:
        results = list(executor.map(fixture, range(count)))
    return {"submissions": count, "workers": workers,
            "review_required": sum(status == "human_review_required" for status, _ in results),
            "blocked": sum(status == "blocked" for status, _ in results),
            "synthetic_requests": sum(calls for _, calls in results),
            "elapsed_seconds": round(time.perf_counter()-started, 4),
            "live_github_verified": False}


if __name__ == "__main__":
    print(json.dumps(benchmark(), sort_keys=True))

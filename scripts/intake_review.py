"""Read-only blob verification and static review for intake inventory."""
import base64
import hashlib
from .revision_source import checked_sha, source_location
from .review_public_evidence import review_text

MAX_BLOB_BYTES = 256 * 1024
MAX_TOTAL_BYTES = 2 * 1024 * 1024


def verified_blob(repository, sha, request, *, limit=MAX_BLOB_BYTES):
    repo, _ = source_location(repository, "inventory")
    sha = checked_sha(sha)
    obj = request("/repos/" + repo + "/git/blobs/" + sha)
    size = obj.get("size")
    if (obj.get("sha") != sha or obj.get("encoding") != "base64"
            or type(size) is not int or not 0 <= size <= limit):
        raise ValueError("Invalid or oversized blob response")
    encoded = obj["content"]
    if not isinstance(encoded, str) or len(encoded) > limit * 2 + 1024:
        raise ValueError("Oversized encoded blob")
    raw = base64.b64decode(encoded.replace("\n", "").replace("\r", ""), validate=True)
    header = ("blob %d\0" % len(raw)).encode("ascii")
    if len(raw) != size or hashlib.sha1(header + raw).hexdigest() != sha:
        raise ValueError("Blob content identity mismatch")
    return raw


def review_inventory(repository, files, request):
    """Report observed bytes and heuristic signals, not a safety certification."""
    results = []
    remaining = MAX_TOTAL_BYTES
    for entry in files:
        item = {"path": entry["path"], "blob": entry["blob"]}
        if entry["size"] > min(MAX_BLOB_BYTES, remaining):
            item["status"] = "unreviewed_budget"
        else:
            raw = verified_blob(repository, entry["blob"], request,
                                limit=min(MAX_BLOB_BYTES, remaining))
            if len(raw) != entry["size"]:
                raise ValueError("Inventory size mismatch")
            remaining -= len(raw)
            try:
                decoded = raw.decode("utf-8")
            except UnicodeDecodeError:
                item["status"] = "unreviewed_binary"
            else:
                item["status"] = "static_review"
                item["signals"] = review_text(decoded)
        results.append(item)
    return {"status": "human_review_required", "runtime_verified": False,
            "files": results, "bytes_reviewed": MAX_TOTAL_BYTES - remaining}

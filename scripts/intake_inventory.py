"""Bounded inventory of an immutable skill directory; never executes its contents."""
import re
from .revision_source import checked_sha, source_location

MAX_ENTRIES = 4096
MAX_DEPTH = 32


def inventory(repository, directory_tree, request):
    repo, _ = source_location(repository, "inventory")
    root = checked_sha(directory_tree)
    pending = [(root, "", 0)]
    files = []
    seen_paths = set()
    count = 0
    while pending:
        tree, prefix, depth = pending.pop()
        if depth > MAX_DEPTH:
            raise ValueError("Inventory depth budget exceeded")
        obj = request("/repos/" + repo + "/git/trees/" + tree)
        if obj.get("sha") != tree or obj.get("truncated"):
            raise ValueError("Incomplete or mismatched inventory")
        for entry in obj["tree"]:
            count += 1
            if count > MAX_ENTRIES:
                raise ValueError("Inventory entry budget exceeded")
            name = entry["path"]
            if (not isinstance(name, str) or name in ("", ".", "..")
                    or re.search(r"[\\/\x00-\x1f\x7f]", name)):
                raise ValueError("Unsafe inventory path")
            path = prefix + name
            if path in seen_paths:
                raise ValueError("Duplicate inventory path")
            seen_paths.add(path)
            sha = checked_sha(entry["sha"])
            kind, mode = entry["type"], entry["mode"]
            if kind == "tree" and mode == "040000":
                pending.append((sha, path + "/", depth + 1))
            elif kind == "blob" and mode in ("100644", "100755"):
                size = entry.get("size")
                if type(size) is not int or size < 0:
                    raise ValueError("Invalid blob size")
                files.append({"path": path, "blob": sha, "size": size,
                              "executable_bit": mode == "100755"})
            else:
                raise ValueError("Unsupported inventory object type")
    if not any(f["path"] == "SKILL.md" for f in files):
        raise ValueError("Missing manifest in inventory")
    return sorted(files, key=lambda f: f["path"])

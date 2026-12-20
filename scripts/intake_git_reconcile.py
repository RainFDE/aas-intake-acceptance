"""Reconcile immutable Git objects; never check out or execute submitted files."""
import argparse
import datetime
import json
import subprocess
from pathlib import Path

from .contributor_intake import MAX_BYTES, parse_catalog
from .intake_changed_paths import generated_only_delta
from .intake_rebase import reconcile_catalog
from .revision_source import checked_sha


def reconcile_git(root, current_sha, head_sha, observed_on):
    current_sha, head_sha = map(checked_sha, (current_sha, head_sha))

    def git(*args):
        return subprocess.run(["git", "--no-replace-objects", *args], cwd=root,
                              check=True, capture_output=True, timeout=30).stdout

    for sha in (current_sha, head_sha):
        if git("cat-file", "-t", sha).strip() != b"commit":
            raise ValueError("Expected exact commit objects")
    ancestors = git("merge-base", "--all", current_sha, head_sha).decode("ascii").splitlines()
    if len(ancestors) != 1:
        raise ValueError("Ambiguous common ancestor")
    ancestor = checked_sha(ancestors[0])
    if not generated_only_delta(git("diff", "--no-renames", "--name-only", "-z", ancestor, head_sha)):
        raise ValueError("Unsafe or non-catalog submitted paths")

    def catalog(sha):
        entry = git("ls-tree", sha, "--", "skills.json").split()
        if len(entry) != 4 or entry[:2] != [b"100644", b"blob"] or entry[3] != b"skills.json":
            raise ValueError("Catalog must be a regular blob")
        blob = checked_sha(entry[2].decode("ascii"))
        if int(git("cat-file", "-s", blob)) > MAX_BYTES:
            raise ValueError("Catalog exceeds intake byte budget")
        return parse_catalog(git("cat-file", "blob", blob))

    current = catalog(current_sha)
    candidate = reconcile_catalog(catalog(ancestor), catalog(head_sha), current,
                                  ancestor_sha=ancestor, current_sha=current_sha,
                                  head_sha=head_sha, observed_on=observed_on)
    return ancestor, current, candidate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, required=True)
    parser.add_argument("--base-sha", required=True)
    parser.add_argument("--head-sha", required=True)
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--proposed", type=Path, required=True)
    args = parser.parse_args()
    ancestor, current, candidate = reconcile_git(
        args.checkout, args.base_sha, args.head_sha,
        datetime.datetime.now(datetime.timezone.utc).date().isoformat())
    for path, data in ((args.base, current), (args.proposed, candidate)):
        with path.open("x", encoding="utf-8") as stream:
            json.dump(data, stream, ensure_ascii=True)
    print(ancestor)


if __name__ == "__main__":
    main()

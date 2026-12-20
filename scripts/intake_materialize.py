"""Materialize only validated generated outputs in a trusted disposable checkout."""
import json
import sys
from pathlib import Path
from .intake_candidate_summary import candidate_summary
from .intake_changed_paths import generated_only_delta


def materialize(bundle, root):
    candidate_summary(bundle)
    files = bundle["files"]
    if not all(isinstance(p, str) and isinstance(v, str) for p, v in files.items()):
        raise ValueError("Invalid candidate file map")
    paths = b"\0".join(p.encode("ascii") for p in files) + b"\0"
    if not generated_only_delta(paths):
        raise ValueError("Unexpected candidate output")
    if not {"skills.json", "README.md", "evidence/revisions.json"} <= files.keys():
        raise ValueError("Missing required outputs")
    root = Path(root).resolve()
    targets = []
    for name, content in files.items():
        target = root / name
        if target.resolve() != target or not target.is_relative_to(root):
            raise ValueError("Unsafe output destination")
        if not target.parent.is_dir():
            raise ValueError("Missing trusted output directory")
        targets.append((target, content))
    for target, content in targets:
        target.write_bytes(content.encode("utf-8"))


if __name__ == "__main__":
    materialize(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")), sys.argv[2])

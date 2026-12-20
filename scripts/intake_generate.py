"""Generate an isolated candidate file map from reviewed intake data."""
import copy
import json
from pathlib import Path

from . import catalog as catalog_tools
from .check_evidence_history import check_history
from .validate_evidence import validate_documents
from .validate_requirements import validate_requirements
from .evidence_index import render_files


def encode(document):
    return json.dumps(document, indent=2, ensure_ascii=False) + "\n"


def generate_candidate(candidate, metrics, previous_revisions, new_revisions,
                       evaluations, requirements):
    """Pure generation; caller must independently authorize and validate publication."""
    revisions = copy.deepcopy(previous_revisions)
    if revisions["schema_version"] != new_revisions["schema_version"]:
        raise ValueError("Revision schema mismatch")
    known = {json.dumps(r, sort_keys=True) for r in revisions["records"]}
    for record in new_revisions["records"]:
        identity = json.dumps(record, sort_keys=True)
        if identity not in known:
            revisions["records"].append(copy.deepcopy(record))
            known.add(identity)
    catalog_tools.validate(candidate, metrics)
    validate_documents(candidate, revisions, evaluations)
    validate_requirements(candidate, revisions, requirements)
    check_history(previous_revisions, revisions)
    files = {"skills.json": encode(candidate),
             "evidence/revisions.json": encode(revisions),
             "README.md": catalog_tools.render(candidate, metrics)}
    for path, content in catalog_tools.render_categories(candidate, metrics).items():
        relative = Path(path).relative_to(catalog_tools.CATEGORY_DIR)
        files["docs/categories/" + relative.as_posix()] = content
    for name, content in render_files(candidate, revisions, evaluations, requirements).items():
        files["evidence/index/" + name] = content.decode("utf-8") if isinstance(content, bytes) else content
    return files

"""Single public-safe decision record for a trusted read-only intake run."""
import argparse
import json
from pathlib import Path
from .intake_summary import public_summary
from .intake_candidate_summary import candidate_summary

STAGES = ("boundary", "inspection", "preparation", "offline_validation", "identity_recheck", "complete")


def decision_report(stage, inspection=None, candidate=None):
    if stage not in STAGES:
        raise ValueError("Unknown stage")
    result = {"schema_version": "1.0.0", "stage": stage,
              "status": "blocked", "candidate_prepared": False,
              "offline_validation_passed": False, "candidate_ci_verified": False,
              "runtime_verified": False, "publication_authorized": False,
              "merge_authorized": False, "next_action": "maintainer_investigation"}
    if inspection is not None:
        result.update(public_summary(inspection))
        result["status"] = "blocked"
    if stage == "complete":
        if candidate is None or inspection is None:
            raise ValueError("Missing completed inspection")
        summary = candidate_summary(candidate)
        if public_summary(inspection) != public_summary(candidate):
            raise ValueError("Inspection identity mismatch")
        result.update(summary)
        result.update(offline_validation_passed=True, next_action="owner_review")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=STAGES, required=True)
    parser.add_argument("--inspection", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    args = parser.parse_args()
    def load(path):
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None
    print(json.dumps(decision_report(args.stage, load(args.inspection),
                                     load(args.candidate)), sort_keys=True))


if __name__ == "__main__":
    main()

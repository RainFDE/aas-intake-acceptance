"""Verify a retained safe receipt against a freshly prepared candidate.

A receipt is not an approval or proof of runner identity. The operator must
obtain it from a successful trusted main workflow run.
"""
import argparse
import json
from pathlib import Path
from .intake_candidate_summary import candidate_summary


def verify_receipt(receipt, bundle):
    expected = candidate_summary(bundle)
    if receipt.get("schema_version") == "1.0.0":
        from .intake_decision_report import decision_report
        expected = decision_report("complete", {"report": bundle["report"]}, bundle)
    if receipt != expected:
        raise ValueError("Candidate receipt mismatch; fresh review required")
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--bundle", type=Path, required=True)
    args = parser.parse_args()
    verify_receipt(json.loads(args.receipt.read_text(encoding="utf-8")),
                   json.loads(args.bundle.read_text(encoding="utf-8")))
    print("Candidate receipt matches; publication still requires explicit approval")


if __name__ == "__main__":
    main()

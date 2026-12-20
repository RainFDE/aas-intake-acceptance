#!/usr/bin/env bash
set -euo pipefail
umask 077
stage=boundary
finish() {
  rc=$?
  trap - EXIT
  if [[ "$rc" != 0 && "$stage" == complete ]]; then stage=identity_recheck; fi
  python -m scripts.intake_decision_report --stage "$stage" --inspection "$RUNNER_TEMP/intake.json" --candidate "$RUNNER_TEMP/approval.json" | tee -a "$GITHUB_STEP_SUMMARY" || exit 1
  exit "$rc"
}
trap finish EXIT
[[ "$PR_NUMBER" =~ ^[0-9]+$ ]]
if [[ "$GITHUB_EVENT_NAME" == "workflow_dispatch" ]]; then
  # Read the open PR's exact identities with a read-only token.
  metadata="$(gh api "repos/$GITHUB_REPOSITORY/pulls/$PR_NUMBER")"
  test "$(jq -r '.state' <<<"$metadata")" = open
  test "$(jq -r '.base.ref' <<<"$metadata")" = main
  test "$(jq -r '.base.repo.full_name' <<<"$metadata")" = "$GITHUB_REPOSITORY"
  HEAD_SHA="$(jq -r '.head.sha' <<<"$metadata")"
fi
BASE_SHA="$(gh api "repos/$GITHUB_REPOSITORY/git/ref/heads/main" --jq .object.sha)"
[[ "$BASE_SHA" =~ ^[0-9a-f]{40}$ ]]
# Never execute a contributor checkout or mix different trusted base versions.
test "$(git rev-parse HEAD)" = "$BASE_SHA"
[[ "$HEAD_SHA" =~ ^[0-9a-f]{40}$ ]]
git fetch --no-tags origin "refs/pull/$PR_NUMBER/head"
test "$(git rev-parse FETCH_HEAD)" = "$HEAD_SHA"
MERGE_BASE="$(python -m scripts.intake_git_reconcile --checkout . --base-sha "$BASE_SHA" --head-sha "$HEAD_SHA" --base "$RUNNER_TEMP/base.json" --proposed "$RUNNER_TEMP/proposed.json")"
[[ "$MERGE_BASE" =~ ^[0-9a-f]{40}$ ]]
echo 'Only reconciled catalog additions are inspected; generated outputs are independently regenerated.'
stage=inspection
result=0
python -m scripts.intake_cli --output "$RUNNER_TEMP/intake.json" --base "$RUNNER_TEMP/base.json" --proposed "$RUNNER_TEMP/proposed.json" --base-sha "$BASE_SHA" --head-sha "$HEAD_SHA" --ancestor-sha "$MERGE_BASE" || result=$?
test "$result" = 0
stage=preparation
python -m scripts.intake_maintainer --repository "$GITHUB_REPOSITORY" --pr "$PR_NUMBER" --bundle "$RUNNER_TEMP/intake.json" --base-directory . --route maintainer --output "$RUNNER_TEMP/approval.json"
# Overlay only generated outputs onto the trusted checkout, never PR code.
stage=offline_validation
python -m scripts.intake_materialize "$RUNNER_TEMP/approval.json" .
python scripts/catalog.py check
python scripts/review_public_evidence.py --format json evidence > "$RUNNER_TEMP/evidence-review.json"
python scripts/validate_evidence.py --revisions evidence/revisions.json --evaluations evidence/evaluations.json
python scripts/validate_requirements.py
python scripts/evidence_index.py --check
python scripts/evidence_index.py --output "$RUNNER_TEMP/candidate-index"
diff -r evidence/index "$RUNNER_TEMP/candidate-index"
git show "$BASE_SHA:evidence/revisions.json" > "$RUNNER_TEMP/base-revisions.json"
python scripts/check_evidence_history.py "$RUNNER_TEMP/base-revisions.json" evidence/revisions.json
stage=identity_recheck
# Recheck live identities after validation before emitting a receipt.
metadata="$(gh api "repos/$GITHUB_REPOSITORY/pulls/$PR_NUMBER")"
test "$(jq -r '.state' <<<"$metadata")" = open
test "$(jq -r '.base.ref' <<<"$metadata")" = main
test "$(jq -r '.base.repo.full_name' <<<"$metadata")" = "$GITHUB_REPOSITORY"
test "$(jq -r '.head.sha' <<<"$metadata")" = "$HEAD_SHA"
test "$(gh api "repos/$GITHUB_REPOSITORY/git/ref/heads/main" --jq .object.sha)" = "$BASE_SHA"
stage=complete

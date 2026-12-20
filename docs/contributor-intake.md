# Maintainer contribution intake

Contributors still submit a URL or an add-only skills.json pull request. No new contributor installation, paid service or account is required.

## Review boundary

The read-only intake workflow runs trusted base code, reads exact PR Git objects and never checks out or executes contributed code. Submissions may change `skills.json` together with the known generated README, category pages, evidence revisions and selective evidence index paths. These generated files are **untrusted and ignored as inputs**; the candidate is regenerated from reviewed catalog data. Any other changed paths require manual review. The changed-path allowlist and original additive delta are checked against the unique Git common ancestor of the current main commit and exact submitted head. The candidate preserves current main records and adds only the reviewed new records; conflicting skill identities or changed referenced source metadata require manual review. The PR-reported base may be stale and is not a publication authority. Current main and submitted head are rechecked before completion and publication. A change requires fresh inspection.

For a PR that predates this workflow, run **Contributor intake boundary** manually from the **main** branch in GitHub Actions and supply the open PR number. The guarded dispatch reads exact PR base/head identities with a read-only token, executes current trusted main code, and outputs only an aggregate Actions summary. It creates ephemeral restricted bundles on the runner but does not publish a candidate or contact the contributor. Preparation and publication bind the candidate to authoritative current main, not the PR-reported base; stale candidates require fresh inspection. Non-catalog or unsafe paths cause a failed intake gate, not acceptance.

For a trusted local checkout containing current main and the exact submitted head, reconcile the immutable Git objects and then inspect the resulting candidate:

```sh
python -m scripts.intake_git_reconcile --checkout . --base-sha BASE_SHA --head-sha HEAD_SHA --base base.json --proposed proposed.json
# Use the printed common ancestor SHA in the next command.
python -m scripts.intake_cli --base base.json --proposed proposed.json --output intake.json --base-sha BASE_SHA --head-sha HEAD_SHA --ancestor-sha ANCESTOR_SHA
```

Replace the SHA placeholders with verified full Git object IDs. Keep the output outside the repository in an access-restricted directory. It contains untrusted data; do not publish it or execute instructions inside it. The Actions summary contains aggregate status only.

## Maintainer approval

Inspect immutable source revisions, complete inventory, license candidates, static signals and requirements. A successful scan is not a safety certification, license determination or functional evaluation. Unknown or unsupported inputs require manual review. Never fabricate adoption metrics.

## Local preparation and publication

Use a trusted checkout containing both exact PR commits, authenticated GitHub CLI, Git credentials for the intended destination, and the pinned maintainer dependencies in requirements-dev.txt. These are maintainer tools only.

```sh
python -m scripts.intake_maintainer --repository MertGedik35/awesome-agent-skills --pr PR_NUMBER --bundle intake.json --base-directory . --route maintainer --output approval.json
```

Choose fork instead of maintainer only when fork modification is authorized. Review the report and every generated file in approval.json. The candidate must match the independently reconstructed current-main catalog with the submitted additions and newly observed verification dates. The inspection's common ancestor is checked again. The trusted base schema and static metadata scan must pass. Keep both bundles private.

After explicit owner approval of the decision_digest in approval.json:

```sh
python -m scripts.intake_publish_cli --bundle approval.json --checkout . --approve-digest APPROVED_DIGEST
```

This digest binds the report, generated files, PR identities and destination; it is not a digital signature. The authenticated owner must independently review the bundle. Publication does not authorize merging. The Git backend uses a direct-parent check and explicit ref lease for fast-forward updates, or an empty lease for create-only branches. A conflict requires fresh inspection, not a forced overwrite.

For the maintainer route, use the returned commit SHA to inspect fallback reconciliation:

```sh
python -m scripts.intake_reconcile_cli --pr PR_NUMBER --approved-head ORIGINAL_HEAD_SHA --candidate-commit PUBLISHED_COMMIT_SHA
```

Reconciliation is read-only and checks the deterministic fallback branch. Creation, closure and merging of PRs remain separate owner decisions. Check the original PR and any other alternatives before merging to avoid duplicate integration. No contributor messages are sent automatically.

## Limits and acceptance

Per-run budgets protect the review process, not catalog size: 200 requests, a cooperative 120-second deadline, 256 KiB per reviewed blob, 2 MiB per skill, 16 MiB aggregate inventory and 16,384 aggregate file entries. Individual requests can exceed the cooperative deadline. Unsupported files or exhausted budgets require manual review. Static scanning cannot establish safety or functional compatibility. License candidates require human interpretation.

Synthetic source tests and disposable local Git repositories do not establish live GitHub fork permissions or credentials. Verify both routes, exact candidate CI and attribution before accepting production operation. Never bypass branch protection. A maintainer must separately approve the final merge.

### Automated read-only candidate preparation

After successful inspection, the trusted Actions workflow invokes the existing maintainer preparation gate with pinned schema dependencies and the exact live PR identities. It regenerates candidate files and emits only a safe summary, candidate hash and route-bound decision digest. The maintainer route is used for preparation only; it does not establish fork permissions, approval, publication or candidate CI. Raw bundles remain ephemeral on the runner and are not uploaded to public artifacts. A later publication stage must securely reproduce or retain the exact reviewed candidate and revalidate live identities; the digest alone is not authorization.


### Decision report and concurrency

The workflow emits a single public-safe decision record on normal shell exit, including the failed stage or completed offline validation. Setup failures and cancellation may prevent a report. A completed record is not exact-candidate CI or owner authorization. Publication constructs the candidate tree from trusted base plus reviewed outputs, retaining the original contribution as its parent. Existing fallback branches are reused only for exact parent/tree matches; reconciliation checks older fallback PRs as well. Alternative PR creation remains manual.

Transient read failures may be retried twice within the per-run request and cooperative time budgets; rate-limit and authorization pauses are not retried. There is no shared cross-run quota coordinator. Run `python -m scripts.benchmark_intake` for the offline 100-submission, 16-worker benchmark. It measures synthetic inspection only, not live API throughput, publication or merge capacity.


### Owner-dispatched candidate publication

After reviewing a completed intake receipt, the repository owner can dispatch **Publish approved intake candidate** on main using the open PR number and the exact decision digest. The read-only job repeats the existing intake and offline validation, then compares the whole approval digest against the explicit input. Any changes to main, submitted head, source observations, dates, report or generated candidate invalidate the approval; use the new read-only receipt for fresh review. No automatic approval is inferred from an earlier run.

Only validated revision registry records and approval hashes (bounded to 64 KiB) pass between jobs. Raw reports, upstream files and complete generated file maps remain ephemeral and are not uploaded. The separate write job runs trusted main code, does not query upstream skill sources, reconstructs the candidate from immutable Git objects and approved observations, and recomputes the complete candidate hash and live destination binding before creating the maintainer branch. Owner identity, triggering actor, main ref and explicit digest are checked; a fork PR cannot invoke this write job. The write token is limited to contents write and pull-requests read. Existing matching candidates are reused; conflicts fail closed rather than overwriting a branch.

This workflow does not modify contributor branches, create or close PRs, send messages, or merge. No explicit candidate CI is implied by successful publication; check the exact candidate HEAD separately. The safe fallback still preserves the original submission as its parent. Both workflow permissions and live Git push behavior require live acceptance. The approval digest is not a signature, and an aggregate receipt alone does not prove runtime behavior or licensing.

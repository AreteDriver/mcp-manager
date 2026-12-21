# Solo-maintainer release policy

Arete MCP has one maintainer, @AreteDriver. While that remains true, the
maintainer may review and accept their own changes after the checks below.
They record that decision in writing. Automated reviews provide findings.
They cannot act as a second person or authorize a merge or publication.

This policy applies to open and future pull requests, including the proposal
that introduces it. The [production readiness checklist](production-readiness.md)
defines the technical tests and supported scope. Both documents apply.

## 1. Review every change through a pull request

Keep a pull request requirement on main with zero required approving reviews.
Keep strict required checks, conversation resolution, and the prohibitions on
force pushes and deletion. Never use an administrator bypass to ship a change.
The zero count applies to all authors. For external contributions, the maintainer
must review the diff and make the merge decision personally. Revisit the rule
and restore independent review when a second trusted maintainer joins.

Before merging, the maintainer must:

1. Check the PR head and base against current main. Review the diff, test
   coverage, compatibility, permissions, and unintended side effects. Inspect
   configuration writes, process execution, secret handling, dependency and
   workflow changes where applicable.
2. Confirm every required check and applicable workflow passed on that revision.
   This includes lint, formatting, strict typing, the nine OS/Python test jobs
   at the 87% coverage floor, three package jobs, documentation, validation,
   Action tests, CodeQL, dependency audit, Bandit and Gitleaks. Deployment is
   intentionally skipped on PRs. Investigate unexpected skips and failures.
3. Address and resolve review findings with evidence. Block on unresolved
   safety defects, regressions or missing required evidence. Ask for an outside
   review when a material risk cannot be assessed alone.
4. Record the merge decision in a maintainer-authored PR comment using the
   form below. Only merge the reviewed head. A new head or base invalidates
   the decision. Recheck the changed diff and rerun applicable checks.

For a release candidate, attach the qualification record before merging.
Ordinary documentation changes need only relevant checks and a merge decision.
GitHub enforces the configured branch rules. The written decisions and any
additional evidence requirements are maintainer responsibilities.

## 2. Qualify the candidate

Record exact revisions, platform and tool versions, commands, check links,
artifact checksums, test outcomes, limitations and recovery steps in the PR.
Redact secrets and private configuration. Use disposable profiles and benign
fixtures. Follow the full [release contract](production-readiness.md), including
fresh wheel installation, upgrade, rollback and the affected user journey.

Distinguish configuration checks, protocol probes and real client calls.
Narrow support claims to the clients and versions demonstrated. A maintainer
walkthrough can establish functional recovery. Only an observed trial with an
unfamiliar participant can substantiate a new-user timing claim. Without such
evidence, mark that claim unverified and omit it from release promises.
Preserve any separately agreed acceptance criteria until explicitly revised.

## 3. Authorize publication separately

After merge, verify the integrated main SHA and its checks. Compare the
integrated tree with the reviewed tree and rerun qualification for the exact
candidate. Record any differences. Verify the package and source versions,
changelog, documentation, security policy and intended tag agree. Confirm
the tag is unused and the rollback plan is viable.

The maintainer records a separate publish decision for the exact main SHA
and version on the release PR. A merge decision alone never permits tagging.
Any change to the release commit or version requires a fresh decision.
Pushing a version tag starts the release workflow. Verify its permissions,
PyPI publishing configuration and environment rules first. Do not assume an
additional manual prompt. Use the release workflow and keep its checks intact.

After publication, verify the GitHub and PyPI downloads against the release
checksums, inspect the SBOM, smoke-test installation and upgrade, and verify
hosted documentation. Record results in the PR. On failure, stop further
promotion and follow the [rollback procedure](production-readiness.md#rollback).
Never move a published tag or silently replace an artifact.

## Decision record

Copy the applicable block into a PR comment. Replace every placeholder.
Record a hold when a gate is incomplete. Do not copy a previous decision
forward to a different revision.

```text
MERGE DECISION — HOLD or APPROVE
Maintainer and UTC date
PR number, head SHA and base SHA
Checks and evidence links
Review findings, residual risks and exclusions
Recovery plan
```

```text
PUBLICATION DECISION — HOLD or AUTHORIZE
Maintainer and UTC date
Release PR, integrated main SHA and exact version tag
Integrated checks, qualification record and artifact digests
Supported claims, known limitations and rollback plan
```

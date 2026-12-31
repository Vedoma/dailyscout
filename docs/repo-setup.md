# Repository Setup — the settings the constitution assumes

Several constitution clauses are enforced by GitHub settings rather than by code in this
repository. Those settings cannot be committed, so they are written down here: this file is
the checklist that makes them auditable instead of assumed. It records what is configured
as of 2026-12-09, when the repository became public.

## 1. Required status checks

| Check | Workflow | Enforces |
| --- | --- | --- |
| `test (3.11)` | [ci.yml](../.github/workflows/ci.yml) | ruff (lint and format) and mypy, which both target 3.11; the test suite and C5's 80% coverage gate |
| `test (3.12)` … `test (3.15)` | [ci.yml](../.github/workflows/ci.yml) | the test suite and C5's 80% coverage gate |
| `security` | [ci.yml](../.github/workflows/ci.yml) | Bandit; part of C7 |
| `spec-lint` | [spec-lint.yml](../.github/workflows/spec-lint.yml) | the checked parts of C1, C3, C4, C5 and C10; on Dependabot's PRs, all but the PR-body Spec Reference |

All of them are required on `main` and on `develop` (§2). Read the `Status` column in
[`constitution.md`](../constitution.md) before assuming a clause is covered: requiring these
checks enforces the parts that column names, and nothing more.

Three more checks run on pull requests without being required, because they do not run on
every one:

| Check | Workflow | Runs when |
| --- | --- | --- |
| `build` (Docker build) | [docker-build.yml](../.github/workflows/docker-build.yml) | the Dockerfile, `pyproject.toml` or `uv.lock` changes; it fails if the image holds any package not at its `uv.lock` version |
| `dependency-review` | [dependency-review.yml](../.github/workflows/dependency-review.yml) | always; it fails only on a dependency change with a moderate or worse vulnerability, or a licence outside the permissive allow-list |
| `Analyze (…)` and `CodeQL` | [codeql.yml](../.github/workflows/codeql.yml) | always, for Python, JavaScript and the workflows; `CodeQL` fails when a pull request adds a security finding of high or critical severity |

## 2. Branch protection

**`main`** — classic branch protection:

- **A pull request with 1 approval**, stale approvals dismissed on new commits.
- **The checks in §1 must pass**, with "require branches to be up to date" on.
- **No force pushes, no deletion.**
- **Administrators may bypass.** The repository has one maintainer, who cannot approve
  their own release pull request. This is a deliberate gap: an owner can step around the
  review, but not unseen, since the merge is recorded.

**`develop`** — the ruleset "develop: green checks, no force pushes":

- **A pull request, with no approval required.** Agents merge their own pull requests
  into `develop` once checks pass, so the gate is the checks, not a reviewer.
- **The checks in §1 must pass**, from GitHub Actions only, so a status posted by anything
  else cannot satisfy them.
- **No force pushes, no deletion, no bypass** — administrators included. A back-merge from
  `main` goes through a pull request too.

**Merged branches are deleted automatically.**

The `adr-status` bot pushes ADR status commits to the **PR branch**, never to trunk, and
never merges.

## 3. CODEOWNERS

[`.github/CODEOWNERS`](../.github/CODEOWNERS) names `@akei9` for everything. Code-owner
review is not required on `main`: with one maintainer it would demand a review the owner
cannot give themselves.

## 4. Security features

All are free for a public repository:

| Feature | What it does here |
| --- | --- |
| **Private vulnerability reporting** | The channel [`SECURITY.md`](../SECURITY.md) names: reports arrive as draft advisories, not public issues |
| **Secret scanning and push protection** | A push containing a recognised credential is blocked; leaked ones are alerted, with non-provider patterns and validity checks. Together with Bandit, this is C7's enforcement |
| **Dependabot alerts and security updates** | A vulnerable dependency raises an alert and a fix pull request |
| **Dependabot version updates** | [`dependabot.yml`](../.github/dependabot.yml): `uv` (pyproject and `uv.lock`), GitHub Actions, and the Dockerfile's digest-pinned base and `uv` images (its Python dependencies come from `uv.lock`), weekly into `develop` |
| **CodeQL** | [codeql.yml](../.github/workflows/codeql.yml): Python, JavaScript (the spec-lint and ADR scripts) and the workflows themselves, on pull requests into `develop` and `main`, on each push to them, and weekly. GitHub's **default setup must stay off** (Settings → Advanced Security): it covers `main` only, and while it is on, GitHub refuses the workflow's results |
| **Dependency review** | §1. It needs the **dependency graph** (Settings → Advanced Security), which the repository's owner turns on; without it the check fails with `Forbidden` |
| **OpenSSF Scorecard** | [scorecard.yml](../.github/workflows/scorecard.yml): weekly and on each push to `main`; it publishes from `main` only |
| **Build provenance** | Releases attest the wheel, the sdist and the GHCR image (`gh attestation verify`); the image also carries an SBOM. The provenance of the wheel and the sdist is also a file on the GitHub release, `dailyscout-<version>.intoto.jsonl`, which `gh attestation verify <file> --bundle <that file>` checks a download against |

## 5. Local hook (each contributor, optional but recommended)

```bash
git config core.hooksPath .githooks
```

This runs `spec-lint` before each commit, so a finding surfaces locally rather than in
review.

## 6. Actions

- **Default `GITHUB_TOKEN` permissions are read-only**, and so is every workflow's
  top-level `permissions`; each job asks for exactly the write scopes it uses.
- **Checkouts don't keep the token** (`persist-credentials: false`), except
  `adr-status.yml`'s checkout of the PR branch, which pushes the status commit back.
- **The release build skips the uv cache**, so nothing another run wrote can reach a
  published artifact.
- **Every action is pinned to a commit SHA**, with its release tag in a comment
  (`uses: actions/checkout@<sha> # v7.0.1`). A moved or hijacked tag can't change what
  runs; Dependabot's `github-actions` updates bump the SHA and the comment together.
- **`uv` is pinned to one version:** by digest in the `Dockerfile`, and by the
  `version` input of the five `setup-uv` steps (`ci.yml` twice, `docker-build.yml`,
  `docs.yml` and `release.yml`). Dependabot updates the `Dockerfile` only, never that input.
  - **When:** each time Dependabot proposes a new `uv` image, in that pull request or
    right after it, so the two do not drift apart.
  - **How:** find the pins with `grep -rn -A3 'setup-uv@' .github/workflows/*.yml` and set
    all five to the `Dockerfile`'s version. `docs.yml` and `release.yml` do not run on pull
    requests, so try their commands with the new version first:
    `uvx uv@X.Y.Z sync --group docs`, `uvx uv@X.Y.Z run mkdocs build --strict` and
    `uvx uv@X.Y.Z run python -m build`.
- **Workflows are audited with [zizmor](https://docs.zizmor.sh/)** (`uvx zizmor --offline
  .github/workflows`). A finding kept on purpose carries an inline
  `# zizmor: ignore[...]` that gives the reason.
- **Pull requests from outside contributors wait for approval** before any workflow runs,
  every time, not only the first. Fork pull requests get no secrets either way; this
  keeps strangers' code off the runners until someone has read it.
- **The comment-triggered workflows** (`adr-status.yml`, `create-followup.yml`) act only
  for commenters with write access and pass comment text through environment variables,
  never into a shell. `adr-status.yml` holds a write-scoped token, so it runs its script
  from the **default branch**, never the pull request's copy; the pull request supplies
  only the ADR file. `issue_comment` runs the default branch's copy of a workflow too, so
  a change to either takes effect once it reaches `main`.

## 7. Packages

- **PyPI:** published by `release.yml` through trusted publishing (environment `pypi`),
  with PEP 740 attestations.
- **GHCR:** `ghcr.io/vedoma/dailyscout`. The package's visibility is set on the package
  itself, not inherited from the repository, and must be **public** for an anonymous
  `docker pull`.
- **Docker Hub:** optional; pushed only when `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN`
  are set (#409).

## Verifying the setup

Open a throwaway PR that deliberately violates a clause — e.g. add a backlog task with one
acceptance criterion — and confirm the merge button is blocked, not merely annotated. A gate
you have not watched fail is a gate you have not got.

One trap while you do this: spec-lint skips the task checks for the whole of
`docs/plan/backlog.md` if the string `[Task Title]` appears anywhere in it, and reports
"passed" either way. Delete the shipped template block before you conclude the gate works.

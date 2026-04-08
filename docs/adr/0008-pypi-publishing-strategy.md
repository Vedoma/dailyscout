# ADR-0008: PyPI Publishing via OIDC Trusted Publishers

## Status

proposed

## Context

Daily Scout needs an automated workflow to publish releases to PyPI when a version tag
is pushed. Two authentication approaches are available:

| Option | Mechanism | Secret management |
|--------|-----------|-------------------|
| **OIDC Trusted Publishers** | GitHub Actions exchanges an OIDC token with PyPI at publish time | None — no long-lived secrets |
| **API Token** | PyPI-scoped token stored as a GitHub Actions secret | Manual rotation, risk of leakage |

### Evaluation criteria

1. **Security** — Does the approach minimise exposure of long-lived credentials?
2. **Maintenance** — Does it require ongoing secret rotation or manual renewal?
3. **Ecosystem adoption** — Is it the recommended approach by PyPI and the Python packaging community?
4. **Setup complexity** — How much one-time configuration is needed?

## Decision

We will use **PyPI Trusted Publishers (OIDC)** for publishing releases.

### Rationale

- **No secrets to manage**: The GitHub Actions workflow requests a short-lived OIDC token
  at publish time. There is no API token to store, rotate, or risk leaking. This aligns
  with the project's security posture established in Phase 6.
- **PyPI recommended**: Trusted publishers are the officially recommended approach by PyPI
  since 2023. The `pypa/gh-action-pypi-publish` action supports it natively.
- **Auditable**: OIDC claims tie each publish to a specific workflow run, commit SHA, and
  actor — providing a verifiable chain of custody for every release.
- **GitHub environment protection**: The workflow uses a `pypi` GitHub environment, enabling
  required reviewers or deployment protection rules if desired.

### Implementation

- `.github/workflows/release.yml` triggers on `v*` tag push
- The `publish-pypi` job uses `permissions: id-token: write` and the `pypi` GitHub environment
- Uses `pypa/gh-action-pypi-publish@release/v1` (no token parameter needed)
- One-time manual setup: register `Vedoma/dailyscout` as a trusted publisher on PyPI

## Consequences

### Positive

- Zero long-lived secrets in the repository
- No token rotation burden for maintainers
- Each publish is cryptographically tied to a specific workflow run
- Follows PyPI best practices and ecosystem conventions

### Negative

- Requires one-time manual configuration on PyPI to register the trusted publisher
- Requires a GitHub environment named `pypi` to be created in repo settings
- Slightly more complex workflow YAML compared to a simple token-based publish

### Neutral

- The workflow only fires on tag push — no risk of accidental publishes from branch pushes
- TestPyPI can use the same OIDC mechanism with a separate environment for dry runs

## References

- [PyPI Trusted Publishers documentation](https://docs.pypi.org/trusted-publishers/)
- [pypa/gh-action-pypi-publish](https://github.com/pypa/gh-action-pypi-publish)
- [GitHub OIDC for cloud deployments](https://docs.github.com/en/actions/deployment/security-hardening-your-deployments/about-security-hardening-with-openid-connect)
- Issue #50: Add PyPI release workflow

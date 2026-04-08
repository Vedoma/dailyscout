# ADR-0009: GitHub Container Registry with Multi-Arch Builds

## Status

proposed

## Context

Daily Scout needs container images for users who prefer Docker-based deployment. Decisions
are needed on the container registry and architecture support.

| Option | Cost (public repos) | Proximity to source | Discoverability |
|--------|--------------------|--------------------|-----------------|
| **GitHub Container Registry (ghcr.io)** | Free | Same platform as source | Via repo packages tab |
| **Docker Hub** | Free (rate-limited pulls) | Separate platform | Docker search, broad reach |

For architecture support:

| Option | Coverage | Build time |
|--------|----------|-----------|
| **amd64 only** | Cloud servers | Fast |
| **amd64 + arm64** | Cloud + Apple Silicon + AWS Graviton | ~2x build time |

### Evaluation criteria

1. **Cost** — Is it free for a public open-source project?
2. **Auth simplicity** — Can CI push without extra secrets?
3. **Architecture coverage** — Does it serve the likely deployment targets?
4. **Migration path** — Can we mirror to Docker Hub later if needed?

## Decision

We will use **GitHub Container Registry (`ghcr.io`)** with **multi-arch builds
(`linux/amd64` + `linux/arm64`)**.

### Rationale

- **Zero extra secrets**: `ghcr.io` authenticates with the built-in `GITHUB_TOKEN` — no
  Docker Hub credentials to configure or rotate.
- **Co-located**: Images live alongside source code, issues, and releases in the same
  GitHub repository. The Packages tab provides native discoverability.
- **Multi-arch coverage**: `linux/amd64` covers traditional cloud VMs and CI runners;
  `linux/arm64` covers Apple Silicon development machines, AWS Graviton instances, and
  ARM-based Kubernetes clusters. This combination covers the vast majority of deployment
  targets for a Python CLI tool.
- **Free**: GitHub Container Registry is free for public repositories with no pull rate limits.

### Implementation

- Multi-stage `Dockerfile`: builder stage (compile wheel) + runtime stage (`python:3.12-slim`)
- `.github/workflows/docker.yml` triggers on `v*` tag push
- Uses `docker/setup-qemu-action` + `docker/setup-buildx-action` for cross-compilation
- Uses `docker/metadata-action` for tag strategy: semver (`v0.4.0`), major.minor (`0.4`), `latest`
- GitHub Actions build cache (`type=gha`) to speed up rebuilds

### Tag strategy

```
ghcr.io/vedoma/dailyscout:0.4.0    # exact version
ghcr.io/vedoma/dailyscout:0.4      # major.minor (latest patch)
ghcr.io/vedoma/dailyscout:latest   # most recent release
```

## Consequences

### Positive

- No additional accounts, tokens, or secrets needed
- Images are discoverable from the GitHub repository Packages tab
- Multi-arch images work on developer laptops (Apple Silicon) and production servers
- Build cache reduces CI time for subsequent builds

### Negative

- Lower discoverability compared to Docker Hub for users who search there first
- QEMU-based ARM cross-compilation is slower than native ARM builds (~2x)

### Neutral

- Docker Hub mirroring can be added later as a separate workflow if broader reach is needed
- The `Dockerfile` and `.dockerignore` are registry-agnostic — switching registries only
  requires changing the workflow, not the build

## References

- [GitHub Container Registry documentation](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry)
- [docker/build-push-action](https://github.com/docker/build-push-action)
- [docker/metadata-action](https://github.com/docker/metadata-action)
- Issue #54: Add Docker image build and push
- Issue #55: Add Docker deployment guide

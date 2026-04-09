# ADR-0009: Dual-Registry Container Strategy with Multi-Arch Builds

## Status

accepted

## Context

Daily Scout needs container images for users who prefer Docker-based deployment. Decisions
are needed on the container registry and architecture support.

| Option | Cost (public repos) | Proximity to source | Discoverability |
|--------|--------------------|--------------------|-----------------|
| **GitHub Container Registry (ghcr.io)** | Free | Same platform as source | Via repo packages tab |
| **Docker Hub** | Free (rate-limited pulls) | Separate platform | Docker search, broad reach |
| **Harbor** | Free (self-hosted) | Self-managed | Internal only |
| **Quay.io** | Free | Separate platform | Moderate |

For architecture support:

| Option | Coverage | Build time |
|--------|----------|-----------|
| **amd64 only** | Cloud servers | Fast |
| **amd64 + arm64** | Cloud + Apple Silicon + AWS Graviton | ~2x build time |

### Evaluation criteria

1. **Cost** — Is it free for a public open-source project?
2. **Auth simplicity** — Can CI push without extra secrets?
3. **Architecture coverage** — Does it serve the likely deployment targets?
4. **Discoverability** — Can users find the images easily?

## Decision

We will publish to **both GitHub Container Registry (`ghcr.io`) and Docker Hub** with
**multi-arch builds (`linux/amd64` + `linux/arm64`)**.

### Rationale

- **Dual-registry for maximum reach**: GHCR provides zero-config CI auth and co-location
  with source code; Docker Hub provides the broadest discoverability (default `docker pull`
  registry, Docker search, Docker Scout). Publishing to both captures both audiences.
- **Single build, dual push**: `docker/build-push-action` supports multiple image names in
  one invocation — the image is built once and pushed to both registries, adding negligible
  overhead.
- **Multi-arch coverage**: `linux/amd64` covers traditional cloud VMs and CI runners;
  `linux/arm64` covers Apple Silicon development machines, AWS Graviton instances, and
  ARM-based Kubernetes clusters.
- **Self-hosted registries (Harbor) rejected**: Operational burden of running and maintaining
  a registry server is not justified for an open-source project. Harbor is better suited for
  enterprises with on-prem or air-gapped requirements.

### Implementation

- Multi-stage `Dockerfile`: builder stage (compile wheel) + runtime stage (`python:3.12-slim`)
- `.github/workflows/docker.yml` triggers on `v*` tag push
- Two `docker/login-action` steps: GHCR (via `GITHUB_TOKEN`) and Docker Hub (via secrets)
- `docker/metadata-action` generates tags for both registries
- Single `docker/build-push-action` pushes to both in one build
- Uses `docker/setup-qemu-action` + `docker/setup-buildx-action` for cross-compilation
- GitHub Actions build cache (`type=gha`) to speed up rebuilds

### Tag strategy

```
ghcr.io/vedoma/dailyscout:0.4.0    # GHCR — exact version
ghcr.io/vedoma/dailyscout:0.4      # GHCR — major.minor
ghcr.io/vedoma/dailyscout:latest   # GHCR — latest release

vedoma/dailyscout:0.4.0            # Docker Hub — exact version
vedoma/dailyscout:0.4              # Docker Hub — major.minor
vedoma/dailyscout:latest           # Docker Hub — latest release
```

### Pre-launch setup

- GHCR: works automatically via `GITHUB_TOKEN` — no setup needed
- Docker Hub: create org/repository, add `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN` secrets

## Consequences

### Positive

- Maximum discoverability across both Docker Hub and GitHub ecosystems
- GHCR requires no additional secrets (zero-config for CI)
- Multi-arch images work on developer laptops (Apple Silicon) and production servers
- Single build step — no duplication of build time for dual push

### Negative

- Docker Hub requires storing `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN` as GitHub secrets
- QEMU-based ARM cross-compilation is slower than native ARM builds (~2x)
- Two registries to monitor for security advisories (though images are identical)

### Neutral

- The `Dockerfile` and `.dockerignore` are registry-agnostic — the dual push is purely a
  workflow concern
- Docker Hub free tier has pull rate limits for anonymous users (100 pulls/6h) but this is
  unlikely to affect an open-source CLI tool

## References

- [GitHub Container Registry documentation](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry)
- [Docker Hub documentation](https://docs.docker.com/docker-hub/)
- [docker/build-push-action](https://github.com/docker/build-push-action)
- [docker/metadata-action](https://github.com/docker/metadata-action)
- Issue #54: Add Docker image build and push
- Issue #55: Add Docker deployment guide

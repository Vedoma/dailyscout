# The base image is pinned by digest, so a build is reproducible; Dependabot proposes
# each rebuild of python:3.12-slim as a pull request.

# Stage 1: Build
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016 AS builder

WORKDIR /build
RUN pip install --no-cache-dir build

COPY pyproject.toml README.md LICENSE NOTICE ./
COPY src/ ./src/

RUN python -m build --wheel
RUN pip install --no-cache-dir --prefix=/install dist/*.whl

# Stage 2: Runtime
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016 AS runtime

COPY --from=builder /install /usr/local

WORKDIR /app

ENTRYPOINT ["dailyscout"]
CMD ["run", "--config", "/app/config.json"]

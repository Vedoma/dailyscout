# Every input is pinned, so a build is reproducible: the base and uv images by digest,
# and the dependencies by uv.lock, each checked against its hash. Dependabot proposes
# updates to all three as pull requests.

FROM ghcr.io/astral-sh/uv:0.13.10@sha256:a3ea1357342c1a4bf9a0c53a3deb1b55379aefa037338d8113d5771efa01774f AS uv

# Stage 1: Build
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016 AS builder
COPY --from=uv /uv /bin/uv

WORKDIR /build
COPY pyproject.toml uv.lock README.md LICENSE NOTICE ./
COPY src/ ./src/

# The runtime dependencies exactly as locked, refused unless every hash matches.
RUN uv export --frozen --no-dev --no-emit-project --format requirements-txt -o requirements.txt \
 && uv pip install --python /usr/local/bin/python --prefix /install \
      --require-hashes --no-deps -r requirements.txt

# Daily Scout itself, with nothing resolved beyond the lock.
RUN uv build --wheel --out-dir dist \
 && uv pip install --python /usr/local/bin/python --prefix /install --no-deps dist/*.whl

# Stage 2: Runtime
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016 AS runtime

COPY --from=builder /install /usr/local

WORKDIR /app

ENTRYPOINT ["dailyscout"]
CMD ["run", "--config", "/app/config.json"]

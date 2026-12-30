# Every input is pinned, so a build is reproducible: the base and uv images by digest,
# and the dependencies by uv.lock, each checked against its hash. Dependabot proposes
# updates to all three as pull requests.

FROM ghcr.io/astral-sh/uv:0.14.0@sha256:63f073253f2826c7776cfd6072c08003422c4ada0ed87c7edc734ad2358f2c7f AS uv

# Stage 1: Build
FROM python:3.12-slim@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76 AS builder
COPY --from=uv /uv /bin/uv

WORKDIR /build

# Only what the export reads, so a change to the source keeps this layer cached.
COPY pyproject.toml uv.lock ./

# The runtime dependencies exactly as locked, refused unless every hash matches.
RUN uv export --frozen --no-dev --no-emit-project --format requirements-txt -o requirements.txt \
 && uv pip install --python /usr/local/bin/python --prefix /install \
      --require-hashes --no-deps -r requirements.txt

# Daily Scout itself, with nothing resolved beyond the lock.
COPY README.md LICENSE NOTICE ./
COPY src/ ./src/
RUN uv build --wheel --out-dir dist \
 && uv pip install --python /usr/local/bin/python --prefix /install --no-deps dist/*.whl

# Stage 2: Runtime
FROM python:3.12-slim@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76 AS runtime

COPY --from=builder /install /usr/local

# An unprivileged user, and a volume for what Daily Scout remembers between runs:
# the store, and the knowledge base beside it, default to /data/dailyscout/.
# /var/lib/dailyscout is where earlier guides put store_path; it is created too, so a
# fresh volume mounted there is writable.
RUN useradd --system --uid 10001 --home-dir /data --no-create-home dailyscout \
 && mkdir -p /data /var/lib/dailyscout \
 && chown dailyscout /data /var/lib/dailyscout
ENV XDG_DATA_HOME=/data
VOLUME /data

WORKDIR /app
USER 10001

ENTRYPOINT ["dailyscout"]
CMD ["run", "--config", "/app/config.json"]

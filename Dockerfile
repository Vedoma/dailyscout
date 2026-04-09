# Stage 1: Build
FROM python:3.12-slim AS builder

WORKDIR /build
RUN pip install --no-cache-dir build

COPY pyproject.toml README.md LICENSE NOTICE ./
COPY src/ ./src/
COPY feeds/ ./feeds/

RUN python -m build --wheel
RUN pip install --no-cache-dir --prefix=/install dist/*.whl

# Stage 2: Runtime
FROM python:3.12-slim AS runtime

COPY --from=builder /install /usr/local
COPY --from=builder /build/feeds/ /app/feeds/

WORKDIR /app

ENTRYPOINT ["dailyscout"]
CMD ["run", "--config", "/app/config.json"]

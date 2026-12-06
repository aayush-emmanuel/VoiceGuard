# Offline deterministic & semantic core; pinned base digest observed in hosted CI.
FROM python:3.13.1-slim-bookworm@sha256:031ebf3cde9f3719d2db385233bcb18df5162038e9cda20e64e08f49f4b47a2f
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app/src
COPY requirements.lock ./
RUN pip install --no-cache-dir --require-hashes -r requirements.lock
COPY --chown=65534:65534 src ./src
COPY --chown=65534:65534 scripts ./scripts
COPY --chown=65534:65534 datasets/samples ./datasets/samples
COPY --chown=65534:65534 datasets/scenarios ./datasets/scenarios
COPY --chown=65534:65534 datasets/fixtures ./datasets/fixtures
COPY --chown=65534:65534 datasets/evaluation/human_review_packet.json ./datasets/evaluation/human_review_packet.json
COPY --chown=65534:65534 datasets/semantic ./datasets/semantic
COPY --chown=65534:65534 policies ./policies
COPY --chown=65534:65534 models ./models
COPY --chown=65534:65534 migrations ./migrations
COPY --chown=65534:65534 frontend ./frontend
COPY --chown=65534:65534 benchmarks ./benchmarks
USER 65534:65534
CMD ["python", "scripts/run.py"]

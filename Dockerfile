# Offline deterministic core; digest observed in successful GitHub CI.
FROM python:3.13.1-slim-bookworm@sha256:031ebf3cde9f3719d2db385233bcb18df5162038e9cda20e64e08f49f4b47a2f
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY --chown=65534:65534 src ./src
COPY --chown=65534:65534 scripts ./scripts
COPY --chown=65534:65534 datasets/samples ./datasets/samples
COPY --chown=65534:65534 datasets/scenarios ./datasets/scenarios
COPY --chown=65534:65534 policies ./policies
USER 65534:65534
CMD ["python", "scripts/run.py"]


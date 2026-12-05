# Offline deterministic core. Pin registry digest before release.
FROM python:3.13.1-slim-bookworm
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY --chown=65534:65534 src ./src
COPY --chown=65534:65534 scripts ./scripts
COPY --chown=65534:65534 datasets/samples ./datasets/samples
COPY --chown=65534:65534 datasets/scenarios ./datasets/scenarios
COPY --chown=65534:65534 policies ./policies
USER 65534:65534
CMD ["python", "scripts/run.py"]


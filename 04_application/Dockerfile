FROM docker.io/library/python@sha256:4a68d3169325c47e1bafbb86425220f03fbdff6f079a419e8d39407183288217 AS dependencies
WORKDIR /build
COPY requirements.lock .
COPY wheelhouse /wheels
RUN python -m venv /opt/venv && /opt/venv/bin/pip install --no-index --find-links=/wheels --require-hashes -r requirements.lock && /opt/venv/bin/pip check

FROM docker.io/library/python@sha256:4a68d3169325c47e1bafbb86425220f03fbdff6f079a419e8d39407183288217 AS runtime
ENV PATH="/opt/venv/bin:$PATH" PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY --from=dependencies /opt/venv /opt/venv
COPY app /app/app
LABEL org.opencontainers.image.title="Rahmati Task API" org.opencontainers.image.version="0.8.0" org.opencontainers.image.authors="naser rahmati"
USER 10001:10001
EXPOSE 8080
HEALTHCHECK --interval=5s --timeout=3s --start-period=5s --retries=3 CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=2).close()"]
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "1", "--no-proxy-headers", "--no-access-log"]

FROM runtime AS test
USER 0:0
COPY requirements-test.lock /tmp/requirements-test.lock
COPY test-wheelhouse /test-wheels
RUN pip install --no-index --find-links=/test-wheels --require-hashes -r /tmp/requirements-test.lock && pip check
COPY tests /app/tests
USER 10001:10001
CMD ["python", "-m", "unittest", "discover", "-s", "tests", "-p", "test_api.py", "-v"]

FROM runtime AS final

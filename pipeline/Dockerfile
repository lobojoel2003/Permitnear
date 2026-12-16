# syntax=docker/dockerfile:1.7
# Permitnear pipeline: scrapers, ingest, alerts worker (Apache-2.0)

FROM python:3.13-slim AS build
WORKDIR /src
RUN pip install --no-cache-dir build==1.2.2.post1
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
RUN python -m build --wheel --outdir /dist

FROM python:3.13-slim
ARG VERSION=0.0.0
ARG BUILD=dev
ARG REVISION=unknown
LABEL org.opencontainers.image.title="permitnear-pipeline" \
      org.opencontainers.image.description="Scrapers, geocoding and email/SMS alerts for proposed air permits" \
      org.opencontainers.image.source="https://github.com/lobojoel2003/Permitnear" \
      org.opencontainers.image.licenses="Apache-2.0" \
      org.opencontainers.image.version="${VERSION}" \
      org.opencontainers.image.revision="${REVISION}"
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PERMITNEAR_BUILD=${BUILD}
COPY --from=build /dist/*.whl /tmp/
RUN pip install --no-cache-dir /tmp/*.whl && rm /tmp/*.whl \
    && useradd --create-home --uid 10001 permitnear
USER permitnear
WORKDIR /home/permitnear
ENTRYPOINT ["permitnear"]
CMD ["worker", "--ingest-now"]

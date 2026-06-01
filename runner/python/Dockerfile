FROM python:3.11-slim-bookworm

ENV DEBIAN_FRONTEND=noninteractive \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONDONTWRITEBYTECODE=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl git jq wget \
    && mkdir -p /workspace \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace

CMD ["python"]

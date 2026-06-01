FROM python:3.11-slim-bookworm

# nikto lives in Debian's non-free component; enable contrib + non-free before installing
RUN sed -i 's/^Components: main$/Components: main contrib non-free/' /etc/apt/sources.list.d/debian.sources \
    && apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates curl dirb dnsrecon dnsutils gobuster \
    netcat-openbsd nikto nmap sslscan whois \
    && mkdir -p /usr/share/wordlists/dirb \
    && if [ -f /usr/share/dirb/wordlists/common.txt ]; then \
        ln -sf /usr/share/dirb/wordlists/common.txt /usr/share/wordlists/dirb/common.txt; \
    fi \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ ./app/

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

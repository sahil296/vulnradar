# VulnRadar Progress and Error Log

## Project
- Repository: `https://github.com/sahil296/vulnradar`
- Platform: macOS (Apple Silicon / M1)
- Objective: production-grade VulnRadar with AI, Docker, and Jenkins pipeline hardening

## What Has Been Completed

### Backend
- Added AI module under `backend/app/ai/`:
  - `ollama_client.py`
  - `web_search.py`
  - `attack_chains.py`
  - `commentary.py`
- Added AI endpoints:
  - `POST /ai/chat`
  - `POST /ai/analyze/{scan_id}`
  - `GET /ai/search`
  - `GET /ai/commentary`
  - `GET /ai/status`
- Added production hardening in `backend/app/main.py`:
  - restricted CORS config from settings
  - in-memory rate limiting (`60 req/min/IP`)
  - request logging middleware (`method`, `path`, `status`, `duration`)
  - security headers middleware
- Updated scanner execution base:
  - `backend/app/scanners/base.py` now uses local Python subprocess execution only
  - scanner tools run inside the backend Linux container, not a Kali sidecar
- Added scan orchestration safeguards in `backend/app/services/scan_service.py`:
  - scan timeout handling (600s via settings)
  - status transition logging and failure handling
- Improved CVE lookup in `backend/app/agent/cve_lookup.py`:
  - TTL cache
  - cache size limit with eviction
  - NVD 429 retry behavior
  - structured logging for cache hit/miss and errors
- Improved risk scoring in `backend/app/agent/risk_scorer.py`:
  - clamped score range [0, 100]
  - score explanation string generation
- Updated orchestrator to store score explanations in findings.
- Added `score_explanation` field to:
  - `backend/app/models/finding.py`
  - `backend/app/schemas/finding.py`
- Added DB compatibility patch in `backend/app/database.py`:
  - adds `score_explanation` column if missing
- Extended config in `backend/app/config.py`:
  - cors/rate-limit/cache/timeout settings
  - ignores unrelated env keys in shared `.env`

### Frontend
- Added shared API config:
  - `frontend/src/api/config.js`
- Updated API wiring to use `REACT_APP_API_URL` (no hardcoded backend URLs).
- Implemented/reworked components and views:
  - `CVETooltip.jsx`
  - `AIAnalysisPanel.jsx`
  - `AIStatusBadge.jsx`
  - `AIChatbot.jsx` (full rewrite)
  - `LiveTerminal.jsx` (full rewrite)
  - `views/dashboard/default/index.jsx` (rewrite)
  - `views/findings/index.jsx` (rewrite)
  - `views/reports/index.jsx` (rewrite)
  - `views/scan/index.jsx` (updated)
- Rebranded/sidebar/nav cleanup:
  - text-only sidebar nav
  - inline SVG brand radar
  - removed direct `react-icons` usage from modified VulnRadar surfaces

### DevOps
- Added/updated:
  - `docker-compose.yml`
  - `docker-compose.prod.yml`
  - `backend/Dockerfile`
  - `frontend/Dockerfile`
  - `frontend/nginx.conf`
  - `prometheus.yml`
  - `sonar-project.properties`
  - `Jenkinsfile`
  - `.env.example`
- Added root `.env` (ignored by git) and updated `backend/.env`, `frontend/.env`.

### Validation Performed
- Backend tests: `24 passed`
- Frontend build: successful (`npm run build`)
- Compose validation:
  - `docker compose config` OK
  - `docker compose -f docker-compose.prod.yml config` OK

## Main Error We Faced

### Docker/Ollama Image Export Failure (critical)
- Error observed:
  - `write /usr/lib/ollama/cuda_v13/libcublas.so.13.1.1.3: input/output error`
  - `target ollama: failed to solve: rpc error ...`
- Context:
  - Happened during Docker image export/import for Ollama
  - On macOS M1 host
  - This points to Docker Desktop disk/image-layer instability under very large CUDA layer handling

## Why This Happened
- The official Ollama container layers include large CUDA-related binaries.
- Even on Apple Silicon (where CUDA is not used), Docker still has to store/extract those layers.
- Disk pressure/corruption inside Docker Desktop VM can trigger I/O write failures and freezing.

## Mitigation Work Done
- Removed the Ollama Docker service and deleted the Docker Ollama files.
- Removed the Kali scanner sidecar from active Compose usage.
- Removed Docker socket execution from backend scanning.
- Backend now runs Linux CLI scanner tools through Python subprocess inside the backend image.
- Backend AI calls now target Ollama Desktop on the macOS host:
  - local backend uses `OLLAMA_BASE=http://localhost:11434`
  - Docker Compose injects `DOCKER_OLLAMA_BASE=http://host.docker.internal:11434` into the backend container
- The configured AI model is now env-driven:
  - `OLLAMA_MODEL=gpt-oss:20b-cloud`
  - cloud models are treated as ready when the Ollama Desktop API is reachable
- Jenkins no longer builds, pulls, tags, or scans an Ollama Docker image.
- Added backend AI status endpoint and graceful fallback behavior so app remains usable when AI is unavailable/loading.

## Current State
- Docker no longer needs to build or pull the large Ollama image.
- Ollama should be installed and run through Ollama Desktop on macOS.
- Current model target: `gpt-oss:20b-cloud` through Ollama Desktop.
- The Docker backend reaches Ollama Desktop through `host.docker.internal:11434`.

## Recommended Immediate Next Steps (macOS M1)
1. Quit and reopen Docker Desktop if it is currently frozen.
2. Remove stale Ollama Docker images/volumes if Docker responds.
3. Start Ollama Desktop.
4. Verify Ollama Desktop can run `gpt-oss:20b-cloud`.
5. Start VulnRadar with `docker compose up -d --build`.

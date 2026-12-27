# Verification record

Preparation environment, 27 December 2026 (AI-assisted implementation).

Environment: Python 3.12.16, FastAPI 0.141.1, Uvicorn 0.52.1, HTTPX 0.28.1, PyYAML 6.0.3.

## Verified

- `python -m unittest discover -s tests -v`: 6 tests passed (home/version, configurable deployment version, health/readiness, normal responses, expected 503, bounded metrics and excluded probes/scrapes).
- `python scripts/check_config.py`: passed (cross-checks Compose, Prometheus and Grafana, Kubernetes labels/namespace/ports/security/probes/resources, and CI permissions/events).
- `python -m compileall -q app scripts tests`: passed.
- Actual Uvicorn process bound to loopback, queried with curl: health returned `{"status":"alive"}`, readiness returned `{"status":"ready"}`, demo endpoint returned HTTP 503 as designed, and `/metrics` exposed normal/error counters and duration sum/count samples. No generated screenshots or benchmark claims.
- Installed all declared development dependencies into a fresh Python virtual environment; `ruff check .`, all six API tests and the static config checker passed again. Ruff version: 0.11.13.
- Python tests emitted a Starlette deprecation warning for the HTTPX TestClient transport; all six tests passed.

## Still to verify

- Docker and kubectl were not installed in the preparation environment. Image build, container health/non-root runtime, Compose startup, live Prometheus/Grafana, Kubernetes scheduling and rollback, and the GitHub Actions workflow were therefore not run.
- The static configuration script checks consistency; it is not a substitute for Compose parsing or a Kubernetes server-side schema/runtime check.

Run the README's exercises on a local Docker-capable workstation. Collect your own evidence and modify this record with the dated commands and results. Keep logs free of sensitive hostnames, emails, tokens, paths and other identifying data before publishing.

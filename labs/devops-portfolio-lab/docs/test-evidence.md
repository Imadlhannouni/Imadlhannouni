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

## GitHub hosted CI, run #1

- Lint, all six API tests, static configuration checks, Compose config validation and Docker image build passed.
- The container smoke step failed on its initial readiness request (curl exit 56, connection reset before Uvicorn started). This is consistent with a startup race, not a completed smoke test.
- The revised workflow uses a bounded readiness retry covering connection resets and refused connections, before application HTTP, metrics and non-root checks. Hosted [CI run #2](https://github.com/Imadlhannouni/Imadlhannouni/actions/runs/52134109670) completed successfully: dependency installation, lint, six API tests, static configuration checks, Compose config validation, Docker image build and container smoke (readiness, normal HTTP, metrics and non-root UID) passed.

## Still to verify

- Docker and kubectl were not installed in the preparation environment. Hosted CI run #2 validated Compose config, the image build and the API container smoke test. The full Compose services stack, live Prometheus/Grafana, Kubernetes scheduling and rollback were not executed and still require verification.
- The static configuration script checks consistency; it is not a substitute for Compose parsing or a Kubernetes server-side schema/runtime check.

Run the README's exercises on a local Docker-capable workstation. Collect your own evidence and modify this record with the dated commands and results. Keep logs free of sensitive hostnames, emails, tokens, paths and other identifying data before publishing.

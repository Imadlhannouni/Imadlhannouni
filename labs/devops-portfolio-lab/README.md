# DevOps Portfolio Lab

[![DevOps portfolio lab CI](https://github.com/Imadlhannouni/Imadlhannouni/actions/workflows/devops-portfolio-lab.yml/badge.svg?branch=main)](https://github.com/Imadlhannouni/Imadlhannouni/actions/runs/52134109670)

An **independent local learning lab** that demonstrates how a small stateless API can be tested, packaged, deployed, monitored and rolled back. The application is intentionally simple so the focus is infrastructure rather than business logic.

> **AI-assisted implementation:** the initial code and documentation were prepared with AI assistance. No private or team-project code, environment, credentials or production data were used. This is a learning project, not a commercial production system. Review, run and explain the lab yourself before describing it as your own practical experience.

## Architecture

```mermaid
flowchart LR
  DEV["Code change"] --> CI["GitHub Actions: lint, tests, config checks, image build and smoke test"]
  CI --> IMAGE["Container image"]
  IMAGE --> COMPOSE["Docker Compose: one API"]
  IMAGE --> K8S["Local Kubernetes: two API replicas"]
  USER["Local user"] --> COMPOSE
  COMPOSE -->|metrics scrape| PROM["Prometheus"]
  PROM --> GRAF["Grafana: provisioned dashboard"]
  USER -->|port-forward| K8S
```

Compose and local Kubernetes are **separate exercises**: the Compose Prometheus target is the Compose app, not the Kubernetes Pods.

| Component | Demonstrates |
| --- | --- |
| FastAPI | HTTP endpoints, health/readiness and bounded application metrics |
| Docker | Non-root image, health check and pinned direct Python dependencies |
| Compose | Three services, local ports, internal DNS and persistent metrics/dashboard state |
| GitHub Actions | Lint, API tests, structural checks, image build and smoke test |
| Kubernetes | Deployment, Service, two replicas, probes, resource limits and rollback |
| Prometheus / Grafana | Scrape target, request rate, error rate and average request duration |

## Prerequisites

- Docker Engine with the Compose plugin and access to download images.
- Python 3.12 (for the local test path).
- `curl` (for examples).
- Optional: `kind` and `kubectl` for the local Kubernetes exercise.

Official references: [Docker Compose](https://docs.docker.com/compose/), [kind quick start](https://kind.sigs.k8s.io/docs/user/quick-start/), [Kubernetes deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/), [Prometheus exposition formats](https://prometheus.io/docs/instrumenting/exposition_formats/).

## 1. Test locally

From the project directory:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
ruff check .
python -m unittest discover -s tests -v
python scripts/check_config.py
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

From another terminal:

```bash
curl -f http://127.0.0.1:8000/healthz
curl -f http://127.0.0.1:8000/readyz
curl -f http://127.0.0.1:8000/
curl -f http://127.0.0.1:8000/api/hello/devops
curl -i http://127.0.0.1:8000/api/demo-error   # intentionally returns HTTP 503
curl -f http://127.0.0.1:8000/metrics
```

The health endpoint checks whether the app responds. Readiness is separate so it can later represent dependencies; this stateless demonstration has no database dependency. Probe requests and Prometheus scrapes are excluded from application request metrics. Dynamic URL values are not used as labels, to avoid unbounded cardinality.

Stop the Python server before starting Compose to avoid a port conflict.

## 2. Run the Compose monitoring stack

```bash
cp .env.example .env
# Optional: change the local Grafana password in .env.
docker compose config --quiet
docker compose up -d --build
docker compose ps
```

| Service | Local URL |
| --- | --- |
| API documentation | http://127.0.0.1:8000/docs |
| API metrics | http://127.0.0.1:8000/metrics |
| Prometheus targets | http://127.0.0.1:9090/targets |
| Grafana | http://127.0.0.1:3000 |

Grafana uses the username/password from `.env` (sample defaults: `admin` / `lab-only-change-me`). On first launch, select the **DevOps Lab** folder, then the **DevOps Portfolio Lab** dashboard. The Prometheus datasource and dashboard are provisioned automatically. Credentials are local examples only, not real secrets. Grafana persists its database; changing the environment variables after the first run might not reset its existing password.

Generate a few minutes of normal traffic and intentional errors:

```bash
for i in $(seq 1 90); do
  curl -fsS http://127.0.0.1:8000/api/hello/lab >/dev/null
  if [ $((i % 10)) -eq 0 ]; then
    curl -s -o /dev/null http://127.0.0.1:8000/api/demo-error
  fi
  sleep 1
done
```

Verify Prometheus reports `up{job="lab-api"} == 1`. Grafana shows application target availability, requests per second, 5xx responses per second and mean request duration, given at least two scrape samples. A panel may initially show no data; the 5xx series starts with a deliberate 503, and mean duration is undefined when there are no requests.

Useful PromQL:

```promql
sum(rate(lab_http_requests_total[1m]))
sum(rate(lab_http_requests_total{status_class="5xx"}[1m]))
sum(rate(lab_http_request_duration_seconds_sum[1m]))
  / sum(rate(lab_http_request_duration_seconds_count[1m]))
```

The duration metric is a minimal summary with sum and count, not a latency percentile. A production service should use the official client and a suitable histogram.

Check the app is not running as root:

```bash
docker compose exec app id
docker compose logs --tail 30 app
```

Stop containers while keeping Grafana and Prometheus data:

```bash
docker compose down
```

## 3. Run Kubernetes locally (kind)

The manifests use a preloaded local image. This avoids registry accounts and cloud credentials.

```bash
kind create cluster --name devops-lab
docker build -t devops-portfolio-lab:1.0.0 .
kind load docker-image devops-portfolio-lab:1.0.0 --name devops-lab
kubectl apply -f k8s/
kubectl -n devops-lab rollout status deployment/devops-portfolio-lab --timeout=120s
kubectl -n devops-lab get pods,svc
kubectl -n devops-lab port-forward svc/devops-portfolio-lab 8080:8000
```

From another terminal:

```bash
curl -f http://127.0.0.1:8080/
curl -f http://127.0.0.1:8080/readyz
```

If image loading went correctly, both Pods should become Ready. The Service selects the Pods by label. Health/readiness paths, CPU and memory requests/limits, and the local image tag are defined in the Deployment. The manifests use `imagePullPolicy: Never` for the local lab; use an appropriate registry and pull policy when deploying elsewhere.

### Demonstrate a rollout and rollback

Create a second image with a different reported version. Stop an earlier port-forward before restarting it after a rollout; the selected Pod might be replaced.

```bash
docker build --build-arg APP_VERSION=2.0.0 -t devops-portfolio-lab:2.0.0 .
kind load docker-image devops-portfolio-lab:2.0.0 --name devops-lab
kubectl -n devops-lab set image deployment/devops-portfolio-lab app=devops-portfolio-lab:2.0.0
kubectl -n devops-lab rollout status deployment/devops-portfolio-lab --timeout=120s
kubectl -n devops-lab rollout history deployment/devops-portfolio-lab
kubectl -n devops-lab port-forward svc/devops-portfolio-lab 8080:8000
```

From another terminal, verify `curl -f http://127.0.0.1:8080/` reports version 2.0.0, then stop the port-forward. Roll back:

```bash
kubectl -n devops-lab rollout undo deployment/devops-portfolio-lab
kubectl -n devops-lab rollout status deployment/devops-portfolio-lab --timeout=120s
kubectl -n devops-lab port-forward svc/devops-portfolio-lab 8080:8000
```

Verify the root endpoint returns version 1.0.0. This rollback requires the older local image and Deployment revision to remain available. Run `kind delete cluster --name devops-lab` only when finished; it removes that demo cluster.

## 4. CI workflow

`.github/workflows/ci.yml` runs on pushes and pull requests:

1. Install Python development dependencies and lint the source.
2. Run the API tests and structural config checks.
3. Validate the Compose config.
4. Build the container image.
5. Run the image locally, check `/readyz`, application traffic, metrics and the user ID.

The workflow has read-only repository permissions, does not push an image, and has no deployment credentials. This is **CI**, not automated CD. This portfolio copy lives in a subdirectory. The active [repository-level workflow](../../.github/workflows/devops-portfolio-lab.yml) uses that directory for its checks; the included standalone workflow is preserved for reuse in a dedicated repository. Inspect real runs and troubleshoot failures. Do not add a green badge until a real workflow has passed.

## Evidence and verification status

The initial implementation was checked in the preparation environment. See [test evidence](docs/test-evidence.md) for what passed and what remains unverified. The hosted GitHub Actions run passed lint, API tests, configuration checks, Docker build and a non-root container smoke test. The full Compose monitoring stack and a live Kubernetes cluster still need to be run locally. The instructions above are not proof of live Grafana or Kubernetes execution.

## Learning checklist before presenting it in an interview

- [ ] Run the API and tests; explain the difference between health and readiness.
- [ ] Build the image, inspect its layers, run `id` inside it and explain non-root execution.
- [ ] Run Compose, explain host ports versus service DNS and verify the Prometheus scrape.
- [ ] Generate real traffic, explain the dashboard expressions and collect a screenshot.
- [ ] Trigger a real GitHub Actions run, inspect its output and deliberately break/fix one test.
- [ ] Deploy to kind, explain the Deployment versus Service, then demonstrate a rollback.
- [ ] Save genuine screenshots or sanitized command output of your own run, not generated mockups.

### Limitations and next steps

- Local-only lab; no TLS, production authentication, ingress, database or high availability.
- The intentional error route is a teaching mechanism. Do not expose it to production.
- Metrics are process-local and reset at restart; Compose scrapes one instance. In Kubernetes each replica has its own counters and needs independent scraping/aggregation.
- No managed cloud infrastructure is provisioned; the existing Terraform K3s lab is a separate project.
- Direct dependency and monitoring image versions are pinned; transitive packages, runner images and the Python base-image digest are not completely locked.
- Basic static checks cannot establish runtime compatibility. Run Compose and Kubernetes exercises to verify them. Add an image vulnerability scan, version/digest refresh process and dependency lock before adapting to production.

Image versions selected for this lab: [Prometheus 3.17.0](https://github.com/prometheus/prometheus/releases/tag/v3.17.0), [Grafana 13.4.1](https://grafana.com/grafana/download/13.4.1?edition=oss&platform=docker).

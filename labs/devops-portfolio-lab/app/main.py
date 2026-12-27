"""Stateless HTTP service with bounded Prometheus text metrics."""

import os
from collections import defaultdict
from threading import Lock
from time import perf_counter

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, PlainTextResponse

EXCLUDED_PATHS = frozenset({"/healthz", "/readyz", "/metrics"})
KNOWN_ROUTES = frozenset({"/", "/api/hello/{name}", "/api/demo-error"})


class Metrics:
    """Process-local counters and latency totals; labels never contain user input."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._requests: dict[tuple[str, str], int] = defaultdict(int)
        self._latency: dict[str, float] = defaultdict(float)
        self._counts: dict[str, int] = defaultdict(int)

    def observe(self, route: str, status: int, duration: float) -> None:
        route = route if route in KNOWN_ROUTES else "other"
        status_class = f"{status // 100}xx"
        with self._lock:
            self._requests[route, status_class] += 1
            self._latency[route] += duration
            self._counts[route] += 1

    def render(self) -> str:
        with self._lock:
            requests = sorted(self._requests.items())
            counts = sorted(self._counts.items())
            latency = dict(self._latency)

        lines = [
            "# HELP lab_http_requests_total Completed application HTTP requests.",
            "# TYPE lab_http_requests_total counter",
        ]
        for (route, status), value in requests:
            lines.append(
                f'lab_http_requests_total{{route="{route}",status_class="{status}"}} {value}'
            )

        lines.extend(
            [
                "# HELP lab_http_request_duration_seconds Application request duration.",
                "# TYPE lab_http_request_duration_seconds summary",
            ]
        )
        for route, count in counts:
            lines.append(f'lab_http_request_duration_seconds_count{{route="{route}"}} {count}')
            lines.append(
                f'lab_http_request_duration_seconds_sum{{route="{route}"}} {latency[route]:.9f}'
            )
        return "\n".join(lines) + "\n"


def create_app() -> FastAPI:
    """Create an isolated application instance (also convenient for tests)."""
    version = os.getenv("APP_VERSION", "1.0.0")
    metrics = Metrics()
    api = FastAPI(title="DevOps Portfolio Lab", version=version)

    @api.middleware("http")
    async def record_metrics(request: Request, call_next):
        if request.url.path in EXCLUDED_PATHS:
            return await call_next(request)

        started = perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            route = getattr(request.scope.get("route"), "path", "other")
            metrics.observe(route, status, perf_counter() - started)

    @api.get("/")
    def home() -> dict[str, str]:
        return {"service": "devops-portfolio-lab", "version": version}

    @api.get("/api/hello/{name}")
    def hello(name: str) -> dict[str, str]:
        return {"message": f"Hello, {name}!"}

    @api.get("/api/demo-error")
    def demo_error() -> JSONResponse:
        # Intentional, deterministic failure for the local monitoring exercise.
        return JSONResponse(
            status_code=503,
            content={"detail": "Intentional lab error for the monitoring demo."},
        )

    @api.get("/healthz")
    def health() -> dict[str, str]:
        return {"status": "alive"}

    @api.get("/readyz")
    def readiness() -> dict[str, str]:
        # This stateless lab has no external dependencies to probe.
        return {"status": "ready"}

    @api.get("/metrics", include_in_schema=False)
    def scrape() -> PlainTextResponse:
        return PlainTextResponse(
            metrics.render(),
            headers={"Content-Type": "text/plain; version=0.0.4; charset=utf-8"},
        )

    return api


app = create_app()

import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import create_app


class APITest(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(create_app())

    def tearDown(self) -> None:
        self.client.close()

    def test_home_and_version(self) -> None:
        result = self.client.get("/")
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()["service"], "devops-portfolio-lab")

    def test_build_version_is_configurable(self) -> None:
        with patch.dict("os.environ", {"APP_VERSION": "2.0.0"}):
            with TestClient(create_app()) as client:
                self.assertEqual(client.get("/").json()["version"], "2.0.0")

    def test_probes(self) -> None:
        self.assertEqual(self.client.get("/healthz").json(), {"status": "alive"})
        self.assertEqual(self.client.get("/readyz").json(), {"status": "ready"})

    def test_hello(self) -> None:
        self.assertEqual(self.client.get("/api/hello/Imad").json(), {"message": "Hello, Imad!"})

    def test_intentional_error(self) -> None:
        self.assertEqual(self.client.get("/api/demo-error").status_code, 503)

    def test_metrics_use_bounded_labels(self) -> None:
        for name in ("red", "blue", "green"):
            self.client.get(f"/api/hello/{name}")
        self.client.get("/api/demo-error")
        self.client.get("/unknown-user-supplied-path")
        self.client.get("/healthz")
        self.client.get("/readyz")

        scrape = self.client.get("/metrics")
        self.assertEqual(scrape.status_code, 200)
        self.assertIn("version=0.0.4", scrape.headers["Content-Type"])
        self.assertIn(
            'lab_http_requests_total{route="/api/hello/{name}",status_class="2xx"} 3',
            scrape.text,
        )
        self.assertIn(
            'lab_http_requests_total{route="/api/demo-error",status_class="5xx"} 1',
            scrape.text,
        )
        self.assertIn('lab_http_requests_total{route="other",status_class="4xx"} 1', scrape.text)
        self.assertIn('lab_http_request_duration_seconds_count{route="/api/hello/{name}"} 3',
                      scrape.text)
        for excluded in ("red", "blue", "green", "unknown-user-supplied-path", "/healthz", "/readyz",
                         "/metrics"):
            self.assertNotIn(excluded, scrape.text)
        self.assertEqual(self.client.get("/metrics").text, scrape.text)


if __name__ == "__main__":
    unittest.main()

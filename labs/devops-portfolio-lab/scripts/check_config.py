"""Check that lab YAML/JSON files agree without needing a cluster or containers."""

import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def read_yaml(path):
    return yaml.safe_load((ROOT / path).read_text(encoding="utf-8"))


def require(condition, description):
    if not condition:
        raise ValueError(description)


def main():
    compose = read_yaml("compose.yaml")
    services = compose["services"]
    require(set(services) == {"app", "prometheus", "grafana"}, "Unexpected Compose services")
    for service in services.values():
        require(all(port.startswith("127.0.0.1:") for port in service["ports"]), "Non-local port")

    prom = read_yaml("observability/prometheus.yml")
    target = prom["scrape_configs"][0]
    require(target["metrics_path"] == "/metrics", "Unexpected metrics path")
    require(target["static_configs"][0]["targets"] == ["app:8000"], "Incorrect scrape target")

    datasource = read_yaml("observability/grafana/provisioning/datasources/prometheus.yml")
    uid = datasource["datasources"][0]["uid"]
    require(datasource["datasources"][0]["url"] == "http://prometheus:9090", "Bad datasource")

    dashboard = json.loads(
        (ROOT / "observability/grafana/dashboards/devops-lab.json").read_text(encoding="utf-8")
    )
    require(len(dashboard["panels"]) >= 4, "Missing Grafana panels")
    for panel in dashboard["panels"]:
        require(panel["datasource"]["uid"] == uid, "Dashboard references wrong datasource")
        require(bool(panel["targets"][0]["expr"]), "Missing Prometheus expression")

    ns = read_yaml("k8s/00-namespace.yaml")
    deployment = read_yaml("k8s/10-deployment.yaml")
    service = read_yaml("k8s/20-service.yaml")
    namespace = ns["metadata"]["name"]
    require(deployment["metadata"]["namespace"] == namespace, "Deployment namespace mismatch")
    require(service["metadata"]["namespace"] == namespace, "Service namespace mismatch")
    pod = deployment["spec"]["template"]
    labels = pod["metadata"]["labels"]
    require(deployment["spec"]["selector"]["matchLabels"] == labels, "Deployment label mismatch")
    require(service["spec"]["selector"] == labels, "Service selector mismatch")
    container = pod["spec"]["containers"][0]
    require(container["image"] == services["app"]["image"], "Local image tags differ")
    require(container["imagePullPolicy"] == "Never", "Kind lab requires a preloaded image")
    require(pod["spec"]["securityContext"]["runAsNonRoot"], "Container must be non-root")
    require(not container["securityContext"]["allowPrivilegeEscalation"], "Privilege escalation")
    require(container["resources"]["limits"], "Missing resource limits")
    require(container["livenessProbe"]["httpGet"]["path"] == "/healthz", "Wrong liveness probe")
    require(container["readinessProbe"]["httpGet"]["path"] == "/readyz", "Wrong readiness probe")
    require(container["ports"][0]["name"] == service["spec"]["ports"][0]["targetPort"], "Port mismatch")

    ci = read_yaml(".github/workflows/ci.yml")
    require("push" in ci["on"] and "pull_request" in ci["on"], "Missing CI event")
    require(ci["permissions"] == {"contents": "read"}, "Overprivileged workflow")

    print("Static checks passed: Compose, Prometheus, Grafana, Kubernetes and CI configuration.")


if __name__ == "__main__":
    main()

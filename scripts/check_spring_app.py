"""Verify the spring-app contract: /api route, single http port, probes on 8080."""
from pathlib import Path
import subprocess

import yaml


ROOT = Path(__file__).resolve().parents[1]
CHART = ROOT / "charts/spring_app"
VALUES = {"image": "example/spring-app:1", "host": "spring.example.test", "clientId": "fixture", "serviceAccountName": "fixture"}


def render(values, success=True):
    result = subprocess.run(["helm", "template", "spring", str(CHART), "--namespace", "apps", "-f", "-"],
                            input=yaml.safe_dump(values), text=True, capture_output=True)
    assert (result.returncode == 0) == success, result.stderr or result.stdout
    return [item for item in yaml.safe_load_all(result.stdout) if item] if success else result.stderr


def get(resources, kind):
    return next(item for item in resources if item["kind"] == kind)


for values in [VALUES, {**VALUES, "auth": {"proxyService": "spring-proxy"}}]:
    resources = render(values)
    service = get(resources, "Service")
    assert service["spec"]["ports"] == [{"port": 8080, "targetPort": "http", "protocol": "TCP", "name": "http"}]

    container = get(resources, "Deployment")["spec"]["template"]["spec"]["containers"][0]
    assert container["ports"] == [{"name": "http", "containerPort": 8080}]
    env = {item["name"] for item in container["env"]}
    assert not env & {"SERVER_SERVLET_CONTEXT_PATH", "SPRING_ACTUATOR_PORT"}, env
    probes = {name: container[name]["httpGet"] for name in ["livenessProbe", "readinessProbe", "startupProbe"]}
    assert probes == {
        "livenessProbe": {"path": "/actuator/health/liveness", "port": "http"},
        "readinessProbe": {"path": "/actuator/health/readiness", "port": "http"},
        "startupProbe": {"path": "/actuator/health/liveness", "port": "http"},
    }, probes

    rules = get(resources, "HTTPRoute")["spec"]["rules"]
    assert len(rules) == 1
    assert rules[0]["matches"] == [{"path": {"type": "PathPrefix", "value": "/api"}}]
    assert rules[0]["backendRefs"] == [{"name": "spring", "port": 8080}]
    assert ("filters" in rules[0]) == ("auth" in values)

for removed, value in [("basePath", "/api"), ("basePath", "/"), ("springActuatorPort", 8082)]:
    error = render({**VALUES, removed: value}, success=False)
    assert f"`{removed}` was removed" in error, error

print("spring-app routes /api to the single http port and probes actuator on 8080")

"""Verify every backend chart routes only PathPrefix /api and rejects the removed basePath value."""
from pathlib import Path
import subprocess

import yaml


ROOT = Path(__file__).resolve().parents[1]
BACKENDS = ["spring_app", "go_app", "node_app", "rust_app", "python_app"]
VALUES = {"image": "example/app:1", "host": "api.example.test", "clientId": "fixture", "serviceAccountName": "fixture"}


def render(chart, values, success=True):
    result = subprocess.run(["helm", "template", "demo", str(ROOT / "charts" / chart), "--namespace", "apps", "-f", "-"],
                            input=yaml.safe_dump(values), text=True, capture_output=True)
    assert (result.returncode == 0) == success, f"{chart}: {result.stderr or result.stdout}"
    return [item for item in yaml.safe_load_all(result.stdout) if item] if success else result.stderr


for chart in BACKENDS:
    for values in [VALUES, {**VALUES, "appPort": 8090, "auth": {"proxyService": "demo-proxy"}}]:
        resources = render(chart, values)
        rules = next(item for item in resources if item["kind"] == "HTTPRoute")["spec"]["rules"]
        assert len(rules) == 1 and rules[0]["matches"] == [{"path": {"type": "PathPrefix", "value": "/api"}}], (chart, rules)
        assert rules[0]["backendRefs"] == [{"name": "demo", "port": values["appPort"] if "appPort" in values else 8080}], (chart, rules)
        assert not any(item.get("type") == "URLRewrite" for item in rules[0].get("filters", [])), chart
        container = next(item for item in resources if item["kind"] == "Deployment")["spec"]["template"]["spec"]["containers"][0]
        names = {item["name"] for item in container.get("env", [])}
        assert not names & {"BASE_PATH", "SERVER_SERVLET_CONTEXT_PATH"}, (chart, names)
    for base_path in ["/api", "/", "/api/v1"]:
        error = render(chart, {**VALUES, "basePath": base_path}, success=False)
        assert "`basePath` was removed" in error, (chart, error)

# An internal-only Python service has no route, but the removed value is still rejected.
internal = {"image": "example/app:1", "route": {"enabled": False}}
assert not any(item["kind"] == "HTTPRoute" for item in render("python_app", internal))
assert "`basePath` was removed" in render("python_app", {**internal, "basePath": "/api"}, success=False)

print(f"{len(BACKENDS)} backend charts route only /api and reject basePath")

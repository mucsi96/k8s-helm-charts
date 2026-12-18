"""Verify the Python runtime, internal-only routing, configuration and storage chart contracts."""
import base64
import copy
import json
from pathlib import Path
import subprocess

import yaml


ROOT = Path(__file__).resolve().parents[1]
BASE = {"image": "ghcr.io/example/python-app:1", "host": "python.example.test"}
INTERNAL = {"image": BASE["image"], "route": {"enabled": False}}


def render(values, success=True):
    result = subprocess.run(
        ["helm", "template", "demo-python", str(ROOT / "charts/python_app"), "-n", "demo", "-f", "-"],
        input=yaml.safe_dump(values), text=True, capture_output=True,
    )
    if not success:
        assert result.returncode != 0, f"invalid Python configuration rendered successfully: {values}"
        return []
    assert result.returncode == 0, result.stderr
    return [item for item in yaml.safe_load_all(result.stdout) if item]


def get(resources, kind, name=None):
    return next(item for item in resources if item["kind"] == kind and (name is None or item["metadata"]["name"] == name))


minimal = render(BASE)
assert {item["kind"] for item in minimal} == {"Deployment", "Service", "ServiceAccount", "HTTPRoute"}
pod = get(minimal, "Deployment")["spec"]["template"]
container = pod["spec"]["containers"][0]
assert pod["spec"]["serviceAccountName"] == "demo-python"
assert pod["spec"]["automountServiceAccountToken"] is False
assert "azure.workload.identity/use" not in pod["metadata"]["labels"]
assert "lifecycle" not in container and "command" not in container
assert pod["spec"]["securityContext"]["runAsNonRoot"] is True
assert container["securityContext"]["readOnlyRootFilesystem"] is True
assert container["securityContext"]["allowPrivilegeEscalation"] is False
assert container["securityContext"]["capabilities"]["drop"] == ["ALL"]
assert container["volumeMounts"] == [{"name": "tmp", "mountPath": "/tmp"}]
assert pod["spec"]["volumes"] == [{"name": "tmp", "emptyDir": {}}]
assert "envFrom" not in container
assert {item["name"]: item.get("value") for item in container["env"]}["PORT"] == "8080"
assert all(container[key]["httpGet"] == {"path": "/healthz", "port": "http"} for key in ["startupProbe", "readinessProbe", "livenessProbe"])
assert get(minimal, "Service")["spec"]["ports"] == [{"name": "http", "port": 8080, "targetPort": "http", "protocol": "TCP"}]
assert "filters" not in get(minimal, "HTTPRoute")["spec"]["rules"][0]

internal = render(INTERNAL)
assert {item["kind"] for item in internal} == {"Deployment", "Service", "ServiceAccount"}
assert get(internal, "Service")["spec"]["type"] == "ClusterIP"
assert get(internal, "Deployment")["spec"]["template"] == pod
internal = render({**INTERNAL, "host": "ignored.example.test"})
assert not any(item["kind"] in {"HTTPRoute", "Middleware"} for item in internal)

configured = copy.deepcopy(BASE)
configured.update({
    "appPort": 8090, "basePath": "/api", "imagePullSecrets": [{"name": "ghcr-pull"}],
    "health": {"livenessPath": "/live", "readinessPath": "/readyz"},
    "env": {"LOG_LEVEL": "info", "CONFIG_FILE": "/config/app.json"},
    "configFile": [{"name": "app.json", "mountPath": "/config/app.json", "data": base64.b64encode(b'{"mode":"fixture"}').decode()}],
    "envFrom": [{"secretRef": {"name": "external-runtime"}}],
    "extraVolumes": [{"name": "inventory", "configMap": {"name": "external-config"}}],
    "extraVolumeMounts": [{"name": "inventory", "mountPath": "/inventory", "readOnly": True}],
    "persistentVolumeClaims": [{"name": "retained-data", "mountPath": "/data", "accessMode": "ReadWriteOnce", "storageClassName": "", "volumeName": "existing-python-pv", "storage": "5Gi"}],
    "auth": {"proxyService": "demo-oauth2-proxy"},
    "resources": {"requests": {"cpu": "20m", "memory": "400Mi"}, "limits": {"memory": "600Mi"}},
})
resources = render(configured)
pod = get(resources, "Deployment")["spec"]["template"]
container = pod["spec"]["containers"][0]
assert pod["spec"]["imagePullSecrets"] == [{"name": "ghcr-pull"}]
assert {item["name"]: item.get("value") for item in container["env"]}["PORT"] == "8090"
assert container["readinessProbe"]["httpGet"] == {"path": "/readyz", "port": "http"}
assert container["startupProbe"]["httpGet"] == container["readinessProbe"]["httpGet"]
assert container["resources"] == configured["resources"]
assert container["envFrom"] == [{"secretRef": {"name": "demo-python-env"}}, {"secretRef": {"name": "external-runtime"}}]
assert get(resources, "Secret", "demo-python-env")["stringData"]["LOG_LEVEL"] == "info"
assert get(resources, "Secret", "demo-python-config-files")["stringData"]["app.json"] == '{"mode":"fixture"}'
assert {"name": "secret-config-files", "mountPath": "/config/app.json", "subPath": "app.json", "readOnly": True} in container["volumeMounts"]
assert {"name": "tmp", "mountPath": "/tmp"} in container["volumeMounts"]
assert {"name": "inventory", "configMap": {"name": "external-config"}} in pod["spec"]["volumes"]
assert get(resources, "PersistentVolumeClaim")["spec"]["volumeName"] == "existing-python-pv"
assert {"name": "pvc-retained-data", "persistentVolumeClaim": {"claimName": "retained-data"}} in pod["spec"]["volumes"]
assert get(resources, "Middleware")["metadata"]["name"] == "demo-python-auth"
route = get(resources, "HTTPRoute")["spec"]["rules"][0]
assert route["matches"][0]["path"]["value"] == "/api"
assert route["filters"][2]["extensionRef"]["name"] == "demo-python-auth"
assert route["backendRefs"] == [{"name": "demo-python", "port": 8090}]
updated = copy.deepcopy(configured)
updated["env"]["LOG_LEVEL"] = "debug"
after = get(render(updated), "Deployment")["spec"]["template"]["metadata"]["annotations"]
assert pod["metadata"]["annotations"]["checksum/secret_env"] != after["checksum/secret_env"]

identity = copy.deepcopy(INTERNAL)
identity.update({"clientId": "12345678-1234-1234-1234-123456789abc", "serviceAccountName": "python-workload"})
resources = render(identity)
assert get(resources, "Deployment")["spec"]["template"]["metadata"]["labels"]["azure.workload.identity/use"] == "true"
assert get(resources, "ServiceAccount")["metadata"]["annotations"]["azure.workload.identity/client-id"] == identity["clientId"]

for values in [
    {"host": "python.example.test"}, {"image": BASE["image"]}, {**BASE, "appPort": 0},
    {**BASE, "route": {"enabled": True}, "host": ""},
    {**INTERNAL, "auth": {"proxyService": "demo-oauth2-proxy"}},
    {**BASE, "serviceAccount": {"create": False}},
    {**BASE, "env": {"PORT": "9999"}},
    {**BASE, "configFile": [{"name": "app.json", "mountPath": "/config/app.json", "data": "not base64"}]},
]:
    render(values, success=False)

print(json.dumps({"nonRootReadOnlyDefaults": True, "writableTmp": True, "routeOffRendersNoHTTPRoute": True,
                  "standardFilters": True, "configurationRollouts": True, "retainedStorage": True,
                  "optionalAzureIdentity": True, "invalidConfigurationsRejected": 8}))

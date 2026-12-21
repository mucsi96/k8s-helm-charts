# Python App Helm Chart

Deploys Python HTTP services, for example FastAPI on uvicorn. It follows the
`rust-app` chart: the same release/Service/Secret/PVC naming, the shared API
route and authentication from `app-common`, optional Azure Workload Identity and
the same hardened defaults. Unlike the other backend charts, the HTTPRoute can be
turned off for a service that only other workloads in the cluster call.

```bash
helm repo add mucsi96 https://mucsi96.github.io/k8s-helm-charts
helm repo update
helm upgrade my-nlp mucsi96/python-app --install \
  --set image=ghcr.io/example/nlp:1 \
  --set route.enabled=false
```

## Runtime contract

The chart supplies `PORT=<appPort>` and `K8S_POD_IP`. The application must
listen on `0.0.0.0:$PORT`, serve its public endpoints under `/api` (the HTTPRoute
always matches `/api`, without a URL rewrite; see [backend API routing](../../README.md#backend-api-routing)),
and handle SIGTERM gracefully (uvicorn does). Health probes use the same
listener, defaulting to `/healthz`; startup and readiness use
`health.readinessPath`, so a service that loads a model at startup should only
report ready once it is loaded. The startup probe allows 60 s.

The default security context is non-root, read-only root filesystem, no privilege
escalation and all capabilities dropped. The image must set a numeric non-root
`USER` and should not write bytecode at runtime (`PYTHONDONTWRITEBYTECODE=1`).
`/tmp` is an `emptyDir`, because Python's `tempfile` and many libraries need a
writable temporary directory. Mount other writable paths with
`persistentVolumeClaims` or `extraVolumes`.

## Internal-only services

With `route.enabled: false` the chart renders no HTTPRoute and no ForwardAuth
Middleware, `host` is not needed and `auth` is rejected. Other workloads reach the
service at `http://<release>.<namespace>.svc.cluster.local:<appPort>`. Nothing
outside the cluster can reach it through the gateway.

## Values

| Parameter | Meaning | Default |
| --- | --- | --- |
| `image` | Complete versioned container image reference | Required |
| `route.enabled` | Render the HTTPRoute (and the auth Middleware when `auth` is set) | `true` |
| `host` | HTTPRoute hostname | Required when the route is on |
| `appPort` | Container/Service HTTP port and `PORT` | `8080` |
| `auth` | Proxy reference; chart owns API authentication and header policies. Only with the route on | `null` |
| `replicaCount` | Deployment replicas | `1` |
| `imagePullSecrets` | Existing registry credential references | `[]` |
| `serviceAccountName` | Service account name | Release name |
| `serviceAccount.create` | Create the named service account | `true` |
| `serviceAccount.automountServiceAccountToken` | Mount the Kubernetes API token | `false` |
| `serviceAccount.annotations` | Additional service-account annotations | `{}` |
| `clientId` | Optional Azure client ID; enables workload-identity annotation/label | Empty |
| `env` | Values in the chart-owned `<release>-env` Secret | `{}` |
| `envFrom` | Existing Secret/ConfigMap environment references | `[]` |
| `configFile` | `{name, mountPath, data}` entries; `data` is base64 content | `[]` |
| `persistentVolumeClaims` | Same `{name, mountPath, accessMode, storageClassName, volumeName, storage}` shape as Rust | `[]` |
| `extraVolumes`, `extraVolumeMounts` | Existing config/secret or scratch mounts | `[]` |
| `podAnnotations` | Extra rollout/configuration annotations | `{}` |
| `podSecurityContext`, `securityContext` | Pod/container security settings | See values.yaml |
| `terminationGracePeriodSeconds` | Time for graceful shutdown | `30` |
| `lifecycle` | Optional native container lifecycle hooks | `{}` |
| `health.livenessPath`, `health.readinessPath` | HTTP health paths | `/healthz` |
| `resources.requests` | CPU/memory requests | `10m` / `128Mi` |
| `resources.limits` | Memory limit; CPU is not limited by default | `512Mi` |

Python services vary widely in memory (a language model can take several hundred
MB), so set `resources` from measured usage. Configure the chart-owned port with
`appPort`, not `env`. The env/file Secrets are only
created when configured; their checksums roll pods when chart-managed values
change.

## API routing and ForwardAuth

With the route on, routing and authentication work exactly as in the
[Rust App Helm Chart](../rust_app/README.md#api-routing-and-forwardauth).

## Local validation

```bash
python3 scripts/build_app_dependencies.py
helm lint charts/python_app --set image=example/python-app:1 --set route.enabled=false
python3 scripts/check_python_app.py
python3 scripts/check_forwardauth.py
```

The release workflow publishes `mucsi96/python-app` with the `python-app`
version/tag prefix, following the other application charts.

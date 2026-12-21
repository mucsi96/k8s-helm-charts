# k8s-helm-charts

Helm charts for application deployments in Kubernetes

## Overview

This repository contains reusable Helm charts for deploying various types of applications and databases in Kubernetes clusters. Each chart is designed with best practices and includes support for secrets management, and routing.

## Available Charts

- [client_app](#client_app) - Static frontend applications (nginx-based)
- [static_client_app](charts/static_client_app/README.md) - Static frontends on Azure Storage or external HTTPS origins, without client pods
- [node_app](#node_app) - Node.js backend applications
- [spring_app](#spring_app) - Spring Boot Java applications
- [go_app](#go_app) - Go HTTP applications with a management listener
- [rust_app](#rust_app) - Distroless Rust HTTP applications with optional workload identity
- [python_app](#python_app) - Python HTTP applications, optionally internal-only (no HTTPRoute)
- [postgres_db](#postgres_db) - PostgreSQL database
- [redis](#redis) - Redis session store for oauth2-proxy
- [oauth2-proxy-forwardauth](charts/oauth2_proxy_forwardauth/README.md) - Per-app OIDC sessions and Traefik ForwardAuth

---

## client_app

Deploys a static frontend application using nginx, suitable for React, Vue, Angular, or other client-side applications.

### Required Values

| Parameter | Description | Example |
|-----------|-------------|---------|
| `image` | Container image for the application | `myregistry.io/my-app:1.0.0` |
| `appPort` | Application port (nginx port) | `80` |
| `host` | Hostname for the HTTPRoute | `myapp.example.com` |

### Optional Values

| Parameter | Description | Example | Default |
|-----------|-------------|---------|---------|
| `auth` | Same-namespace proxy reference for document authentication | `{proxyService: my-app-oauth2-proxy}` | `null` |
| `env` | Environment variables as key-value pairs | See example below | `{}` |

### Example values.yaml

```yaml
image: myregistry.io/my-frontend-app:1.0.0
appPort: 80
host: myapp.example.com
env:
  API_URL: https://api.example.com
  FEATURE_FLAG: "true"
```

Client apps always use `/` on their own hostname. Nested browser paths are
internally rewritten to `/index.html`. Backend charts always route `/api`; see
[backend API routing](#backend-api-routing).

---

## node_app

Deploys a Node.js backend application with support for Azure Workload Identity and environment variables.

### Required Values

| Parameter | Description | Example |
|-----------|-------------|---------|
| `image` | Container image for the application | `myregistry.io/my-node-app:1.0.0` |
| `appPort` | Application port | `8080` |
| `host` | Hostname for the HTTPRoute | `api.example.com` |
| `serviceAccountName` | Kubernetes service account name | `my-app-sa` |
| `clientId` | Azure AD client ID for workload identity | `12345678-1234-1234-1234-123456789abc` |

### Optional Values

| Parameter | Description | Example | Default |
|-----------|-------------|---------|---------|
| `env` | Environment variables as key-value pairs | See example below | `{}` |

The HTTPRoute always matches `/api`; see [backend API routing](#backend-api-routing).

### Example values.yaml

```yaml
image: myregistry.io/my-node-app:1.0.0
appPort: 8080
host: api.example.com
serviceAccountName: my-node-app-sa
clientId: 12345678-1234-1234-1234-123456789abc
env:
  DATABASE_URL: postgresql://localhost:5432/mydb
  LOG_LEVEL: info
  NODE_ENV: production
```

---

## spring_app

Deploys a Spring Boot application with support for Spring Boot Actuator, Azure Workload Identity, config files, and persistent storage.

The container listens on a single port, 8080. The HTTPRoute always matches
`/api` (see [backend API routing](#backend-api-routing)), so the application
serves its public controllers under `/api` itself.
Actuator runs on the same port; paths outside `/api` (such as `/actuator/**`)
are reachable only from inside the cluster. Liveness, readiness and startup
probes call `/actuator/health/{liveness,readiness}` on port 8080. Upgrading from
the `basePath`/`springActuatorPort` chart is a breaking change; see the
[migration guide](charts/spring_app/README.md#migration-from-the-basepath--actuator-port-chart-breaking).

### Required Values

| Parameter | Description | Example |
|-----------|-------------|---------|
| `image` | Container image for the application | `myregistry.io/my-spring-app:1.0.0` |
| `appPort` | Service port (container port is 8080) | `8080` |
| `host` | Hostname for the HTTPRoute | `api.example.com` |
| `serviceAccountName` | Kubernetes service account name | `my-app-sa` |
| `clientId` | Azure AD client ID for workload identity | `12345678-1234-1234-1234-123456789abc` |
| `springAdminServerHost` | Spring Boot Admin server hostname | `spring-admin.example.com` |
| `springAdminServerPort` | Spring Boot Admin server port | `8080` |

### Optional Values

| Parameter | Description | Example | Default |
|-----------|-------------|---------|---------|
| `env` | Environment variables as key-value pairs | See example below | `{}` |
| `configFile` | Array of config files to mount as secrets | See example below | `[]` |
| `persistentVolumeClaims` | Array of PVCs to create and mount | See example below | `[]` |

### Config File Structure

Each config file entry supports:

| Field | Description | Required |
|-------|-------------|----------|
| `name` | File name | Yes |
| `mountPath` | Full path where the file should be mounted | Yes |
| `data` | Base64-encoded file contents | Yes |

### Persistent Volume Claim Structure

Each PVC entry supports:

| Field | Description | Required | Example |
|-------|-------------|----------|---------|
| `name` | PVC identifier (unique name) | Yes | `data` |
| `mountPath` | Mount path in the container | Yes | `/data` |
| `accessMode` | Access mode for the volume | Yes | `ReadWriteOnce` |
| `storageClassName` | Storage class name | Yes | `standard` |
| `volumeName` | Persistent volume name to bind to | Yes | `pv-data` |
| `storage` | Storage size | Yes | `10Gi` |

### Example values.yaml

```yaml
image: myregistry.io/my-spring-app:1.0.0
appPort: 8080
host: api.example.com
serviceAccountName: my-spring-app-sa
clientId: 12345678-1234-1234-1234-123456789abc
springAdminServerHost: spring-admin.example.com
springAdminServerPort: 8080

env:
  SPRING_PROFILES_ACTIVE: production
  DATABASE_URL: postgresql://localhost:5432/mydb

configFile:
  - name: application.properties
    mountPath: /config/application.properties
    data: c3ByaW5nLmRhdGFzb3VyY2UudXJsPWpkYmM6cG9zdGdyZXNxbDovL2xvY2FsaG9zdDo1NDMyL215ZGI=
  - name: logback.xml
    mountPath: /config/logback.xml
    data: PGNvbmZpZ3VyYXRpb24+PC9jb25maWd1cmF0aW9uPg==

persistentVolumeClaims:
  - name: data
    mountPath: /data
    accessMode: ReadWriteOnce
    storageClassName: standard
    volumeName: pv-data
    storage: 10Gi
  - name: logs
    mountPath: /var/log/app
    accessMode: ReadWriteOnce
    storageClassName: standard
    volumeName: pv-logs
    storage: 5Gi
```

---

## go_app

Deploys Go HTTP services using the same chart structure and values as
`spring_app`, including Azure Workload Identity, environment/config secrets,
HTTPRoute, resources and persistent storage.

The application receives `SERVER_PORT` (default 8080), `MANAGEMENT_PORT`
(default 8082) and `K8S_POD_IP`. Liveness, readiness and startup probes use
the management listener. The HTTPRoute always matches `/api`. Spring-specific
environment variables are replaced by these runtime settings.

```yaml
image: myregistry.io/my-go-app:1.0.0
host: api.example.com
serviceAccountName: my-go-app-sa
clientId: 12345678-1234-1234-1234-123456789abc
env:
  AZURE_KEYVAULT_ENDPOINT: https://example.vault.azure.net/
  STORAGE_DIRECTORY: /app/storage
persistentVolumeClaims:
  - name: go-app-data
    mountPath: /app/storage
    accessMode: ReadWriteOnce
    storageClassName: ""
    volumeName: go-app-data
    storage: 5Gi
```

See [Go App Helm Chart](charts/go_app/README.md) for the complete values.
The release workflow publishes it as
`mucsi96/go-app` using the `go-app` version prefix.

---

## rust_app

Deploys native Rust HTTP services with `LISTEN_ADDR`, configurable `/healthz`
probes, app-owned Gateway API authentication, optional Azure Workload Identity,
existing service-account/configuration reuse and persistent storage. No shell
or JVM is required in the runtime image.

```yaml
image: ghcr.io/example/rust-api:1
host: rust.example.com
env:
  RUST_LOG: info
auth:
  proxyService: rust-oauth2-proxy
```

See [Rust App Helm Chart](charts/rust_app/README.md) for identity, configuration,
PVC, authentication and service-account configuration examples. The release workflow
publishes `mucsi96/rust-app` using the `rust-app` version prefix.

---

## python_app

Deploys Python HTTP services (for example FastAPI on uvicorn) with the same
non-root, read-only root filesystem and `/healthz` probe defaults as `rust_app`,
a writable `/tmp`, and `PORT`/`K8S_POD_IP` from the chart. Set
`route.enabled: false` for a service that is only reachable inside the cluster
through its Service.

```yaml
image: ghcr.io/example/nlp:1
route:
  enabled: false
resources:
  requests:
    cpu: 10m
    memory: 400Mi
  limits:
    memory: 600Mi
```

See [Python App Helm Chart](charts/python_app/README.md) for values and the runtime
contract. The release workflow publishes `mucsi96/python-app` using the
`python-app` version prefix.

---

## postgres_db

Deploys a PostgreSQL database with persistent storage.

### Required Values

| Parameter | Description | Example |
|-----------|-------------|---------|
| `name` | Database name | `myappdb` |
| `port` | PostgreSQL port | `5432` |
| `username` | Database username (stored as secret) | `myuser` |
| `password` | Database password (stored as secret) | `mypassword` |

### Optional Values

| Parameter | Description | Example | Default |
|-----------|-------------|---------|---------|
| `initSql` | SQL script to run on database initialization | `CREATE TABLE users (id SERIAL);` | `""` |
| `persistentVolumeClaim` | Persistent volume claim configuration object | See below | See below |

### Persistent Volume Claim Configuration

The `persistentVolumeClaim` parameter accepts an object with the following fields:

| Field | Description | Example | Default |
|-------|-------------|---------|---------|
| `accessMode` | Access mode for the volume | `ReadWriteOnce` | `ReadWriteOnce` |
| `storageClassName` | Storage class name for the PVC | `standard` | `""` |
| `volumeName` | Persistent volume name to bind to | `pv-postgres-data` | `""` |
| `storage` | Storage size | `10Gi` | `1Gi` |

### Features

- PostgreSQL 18.4 with configurable persistent storage
- Automatic database initialization with custom SQL

### Example values.yaml

```yaml
name: myappdb
port: 5432
username: myuser
password: securepassword123
initSql: |
  CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    username VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT NOW()
  );
  CREATE INDEX idx_username ON users(username);
persistentVolumeClaim:
  accessMode: ReadWriteOnce
  storageClassName: standard
  volumeName: pv-postgres-data
  storage: 10Gi
```

---

## redis

Deploys a single-instance Redis suitable for use as a session store for [oauth2-proxy](https://oauth2-proxy.github.io/oauth2-proxy/).

### Required Values

| Parameter | Description | Example |
|-----------|-------------|---------|
| `password` | Redis AUTH password (stored as a secret) | `changeme` |

### Optional Values

| Parameter | Description | Example | Default |
|-----------|-------------|---------|---------|
| `port` | Service port for Redis | `6379` | `6379` |
| `resources` | Container resource requests/limits | See below | See below |
| `persistentVolumeClaim` | PVC configuration object | See below | See below |

### Persistent Volume Claim Configuration

| Field | Description | Example | Default |
|-------|-------------|---------|---------|
| `accessMode` | Access mode for the volume | `ReadWriteOnce` | `ReadWriteOnce` |
| `storageClassName` | Storage class name for the PVC | `standard` | `""` |
| `volumeName` | Persistent volume name to bind to | `pv-redis-data` | `""` |
| `storage` | Storage size | `1Gi` | `1Gi` |

### Features

- Redis 8.8 with AOF persistence enabled
- Password authentication via Kubernetes secret
- Persistent storage for session durability across restarts
- TCP liveness and authenticated readiness probes

### Example values.yaml

```yaml
password: changeme
port: 6379
persistentVolumeClaim:
  accessMode: ReadWriteOnce
  storageClassName: standard
  volumeName: pv-redis-data
  storage: 1Gi
```

### Using with oauth2-proxy

Configure oauth2-proxy with the following arguments:

```
--session-store-type=redis
--redis-connection-url=redis://:<password>@<release-name>.<namespace>.svc.cluster.local:6379
```

---

## Common Features

### Health Checks

Charts include:
- Health check probes (where applicable)

### Security

- Secrets management for sensitive data
- Azure Workload Identity support (node_app, spring_app, go_app)
- Service accounts with proper permissions

### Routing

- Kubernetes Gateway API `HTTPRoute` resources
- Support for path-based and host-based routing
- Attaches to the shared `traefik` Gateway (`websecure` listener)
- Client and API charts own their authentication middleware/policies using an
  optional `auth` proxy reference; see [application authentication](docs/application-auth.md).
- App charts generate standard header/cache filters and the required auth
  ExtensionRef themselves. Callers configure `auth` rather than manual filters.

### Backend API routing

The backend charts (`spring_app`, `go_app`, `node_app`, `rust_app`,
`python_app`) share one HTTPRoute from `app-common`. It always matches
`PathPrefix /api` on the release host and forwards to the Service `appPort`
without a URL rewrite. Applications serve their public endpoints under `/api`
themselves. Any path outside `/api`, such as health, metrics, `/actuator/**` or
internal endpoints, is reachable only from inside the cluster.

#### Migration from `basePath` (breaking)

The `basePath` value and the `BASE_PATH` environment variable were removed from
all backend charts. (`spring_app` also stops setting `SERVER_SERVLET_CONTEXT_PATH`.)
Setting `basePath` now fails the render. To migrate:

1. Remove `basePath` from the deploy script or values file.
2. Serve the public endpoints under `/api` in the application, instead of
   reading the prefix from `BASE_PATH` or a servlet context path.
3. Keep health and other operational endpoints outside `/api`, so the Gateway
   does not expose them.
4. Update clients that called a prefix other than `/api`.

`spring_app` also drops its separate actuator port; see the
[spring-app migration](charts/spring_app/README.md#migration-from-the-basepath--actuator-port-chart-breaking).

### Resource Management

- Sensible resource requests and limits
- Configurable deployment parameters
- Liveness, readiness and startup probes

---

## Usage

### Shared chart utilities

Container/static client, Spring, Go, Node, Rust and Python charts use the local Helm library
[`libraries/app_common`](libraries/app_common/README.md) for authentication
middleware/filters. The five backend charts also share their API HTTPRoute.
Both client charts share their SPA HTTPRoute.
Application releases still own these resources; the library runs no workloads.

After checkout, run `python3 scripts/build_app_dependencies.py` before rendering
or linting app charts. Published packages bundle the library, so deployment needs
no extra Helm release or repository. Library updates require a version/dependency
bump for all consumers; CI verifies both release bookkeeping and package portability.

### Chart release versioning

Charts publish major-only SemVer tags (`<chart>-N.0.0`). The shared
`get-next-version` action is configured with `suffix: '.0.0'`. It owns source-change
and highest-version selection; no runner-local tag aliases are needed.

`set_chart_version.py` validates the returned counter/tag against the chart name
before writing Helm metadata. An old action that ignores the suffix input fails
before publication instead of silently attempting duplicate versions. The
suffix-aware shared action is available through its documented `@main` channel.
PR validation invokes that released action directly with the chart suffix and
applies its returned outputs before running the chart checks.

Chart-releaser skips already-published versions so unchanged charts and retries
cannot block a new chart release. Release jobs are serialized. Validate this
boundary with `python3 scripts/check_chart_versions.py`.

### Installing a Chart

```bash
helm install my-release ./charts/spring_app -f my-values.yaml
```

### Upgrading a Release

```bash
helm upgrade my-release ./charts/spring_app -f my-values.yaml
```

### Uninstalling a Release

```bash
helm uninstall my-release
```

---

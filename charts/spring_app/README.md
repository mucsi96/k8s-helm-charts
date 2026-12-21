# Spring App Helm Chart

A Helm chart for deploying Spring Boot Java applications with Actuator support.

## Installation

```bash
helm repo add mucsi96 https://mucsi96.github.io/k8s-helm-charts
helm repo update
helm install my-spring-app mucsi96/spring-app
```

## Runtime contract

- The container listens on a single `http` port, 8080. The Service exposes it
  on `appPort`.
- The HTTPRoute always matches `PathPrefix /api` and forwards to that port,
  without a URL rewrite. The chart sets no servlet context path, so the
  application serves its public controllers under `/api` itself. All backend
  charts share this route; see [backend API routing](../../README.md#backend-api-routing).
- Paths outside `/api`, such as `/actuator/**` or internal endpoints, are not
  routed by the Gateway. They can be reached only from inside the cluster.
- The liveness and startup probes call `/actuator/health/liveness`, and the
  readiness probe calls `/actuator/health/readiness`, all on port 8080. Enable
  the Actuator health probe groups (`management.endpoint.health.probes.enabled=true`,
  which is on by default when Spring Boot detects Kubernetes).

## Parameters

| Parameter | Description | Default |
|-----------|-------------|---------|
| `appPort` | Service port that forwards to the container port 8080 | `8080` |
| `persistentVolumeClaims` | List of PVC configurations | `[]` |
| `resources.requests.memory` | Memory request | `300Mi` |
| `resources.requests.cpu` | CPU request | `20m` |
| `resources.limits.memory` | Memory limit | `500Mi` |
| `resources.limits.cpu` | CPU limit | `500m` |

## Migration from the `basePath` / actuator-port chart (breaking)

This release removes the `basePath` and `springActuatorPort` values. Setting
either now fails the render with a message pointing here.

| Before | After |
|--------|-------|
| `basePath` sets the HTTPRoute prefix and `SERVER_SERVLET_CONTEXT_PATH` | The HTTPRoute always matches `/api`. `SERVER_SERVLET_CONTEXT_PATH` is no longer set |
| Separate `actuator` container/Service port 8082 and `SPRING_ACTUATOR_PORT` | Single `http` port 8080. `SPRING_ACTUATOR_PORT` is no longer set |
| Liveness and startup probes on port 8082 | Liveness, readiness and startup probes on port 8080 |

To migrate an application:

1. Remove `--set basePath=...` and `--set springActuatorPort=...` from the
   deploy script or values file.
2. Serve the public controllers under `/api` in the application, for example
   with `@RequestMapping("/api/...")` on the controllers. Do not set
   `server.servlet.context-path`.
3. Remove `management.server.port` (and any `${SPRING_ACTUATOR_PORT}`
   placeholder) from the application configuration, so Actuator runs on the
   main port. Keep `/actuator/**` outside `/api`. The Gateway then does not
   expose it.
4. Make sure `/actuator/health/liveness` and `/actuator/health/readiness`
   respond on port 8080.
5. Update any client or test that called the API with a context path other
   than `/api`, and any in-cluster caller that used Service port 8082.

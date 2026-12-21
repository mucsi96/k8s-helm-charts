{{/* Backend charts call this from route.yaml, also when the route is disabled. */}}
{{- define "app-common.api.rejectBasePath" -}}
{{- if hasKey .Values "basePath" -}}
{{- fail (printf "%s: `basePath` was removed. The HTTPRoute always matches /api; serve public endpoints under /api in the app. See the backend API routing migration in the k8s-helm-charts README." .Chart.Name) -}}
{{- end -}}
{{- end -}}

{{/* Backend HTTPRoute: always PathPrefix /api, no URL rewrite. Paths outside /api stay cluster-internal. */}}
{{- define "app-common.api.route" -}}
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: {{ .Release.Name }}-route
  namespace: {{ .Release.Namespace }}
  labels:
    app: {{ .Release.Name }}
spec:
  parentRefs:
    - name: traefik
      namespace: traefik
      sectionName: websecure
  hostnames:
    - {{ required "host value is required!" .Values.host | quote }}
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: "/api"
      {{- if ne .Values.auth nil }}
      filters:
        {{- include "app-common.auth.apiFilters" . | nindent 8 }}
      {{- end }}
      backendRefs:
        - name: {{ .Release.Name }}
          port: {{ required "appPort value is required!" .Values.appPort }}
{{- end -}}

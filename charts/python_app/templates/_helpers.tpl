{{- define "python-app.serviceAccountName" -}}
{{- default .Release.Name .Values.serviceAccountName -}}
{{- end -}}

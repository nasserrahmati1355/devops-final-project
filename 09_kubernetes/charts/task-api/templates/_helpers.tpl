{{- define "task-api.labels" -}}
app.kubernetes.io/name: task-api
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
app.kubernetes.io/part-of: rahmati-devops-final-project
helm.sh/chart: {{ printf "%s-%s" .Chart.Name .Chart.Version | quote }}
{{- end -}}
{{- define "task-api.selector" -}}
app.kubernetes.io/name: task-api
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end -}}

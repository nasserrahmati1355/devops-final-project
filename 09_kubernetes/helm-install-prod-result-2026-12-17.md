# Verified internal prod installation - 2026-12-17

Evidence source: student-provided output of `bash run-app.sh install prod`.

- Namespace `rahmati-app-prod`; environment `prod`.
- Runtime message `Rahmati task API - production`; application version `0.8.0`.
- Worker `rahmatik8sworker01`; internal Service ClusterIP `10.103.23.118`.
- Image `ghcr.io/nasserrahmati1355/rahmati-task-api@sha256:6540caf9ee9b678ff4adff0466b1dcfdbe0a2912a44206d038cb7ad76c46e6e5`.
- New prod namespace and independent immutable API credential created; no
  credential value was displayed in the supplied output.
- Deployment ready with HTTP probes; Master-to-Service HTTP, Pod-to-Service HTTP,
  Service DNS, authenticated CRUD, unauthorized rejection, metrics and temporary
  task cleanup all passed.
- Master recap: ok=32, changed=4, unreachable=0, failed=0, skipped=7.
- Changed tasks: namespace creation, Secret creation, Helm install, evidence save.

Generated history and non-secret runtime evidence were saved on AlmaLinux under
`06_ansible/artifacts/application/prod-install-TIMESTAMP.json`.
Public HTTPS, ingress deployment and observability remain pending.

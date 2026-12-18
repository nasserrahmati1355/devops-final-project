# Verified internal dev installation - 2026-12-17

Evidence source: student-provided `run-app.sh install dev` final application
report and Ansible recap. The controller keeps the full generated evidence under
`06_ansible/artifacts/application/`; it has not been copied into this source tree.

- Namespace: `rahmati-app-dev`; environment: `dev`; application version: `0.8.0`.
- Actual Worker: `rahmatik8sworker01`.
- Service ClusterIP: `10.104.186.139`.
- Image: `ghcr.io/nasserrahmati1355/rahmati-task-api@sha256:6540caf9ee9b678ff4adff0466b1dcfdbe0a2912a44206d038cb7ad76c46e6e5`.
- Running message: `Rahmati task API - development`.
- HTTP probes configured and Deployment ready.
- Master-to-Service HTTP, Pod-to-Service HTTP and Service DNS passed.
- Unauthenticated write rejected; authenticated CRUD passed.
- Metrics and deletion of the probe task passed.
- Master recap: ok=32, changed=8, unreachable=0, failed=0, skipped=7.

The initial installation is verified. Repeat checks, message upgrade, selected
revision rollback, prod installation and public HTTPS remain pending. Helm history
was not included in the supplied excerpt; read the controller's evidence before
selecting a rollback revision. No credential is recorded here.

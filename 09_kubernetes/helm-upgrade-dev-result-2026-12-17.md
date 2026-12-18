# Verified dev repeat check and upgrade - 2026-12-17

Evidence source: student-provided complete output after applying tooling 0.10.1,
running `run-app.sh check dev`, then `run-app.sh upgrade-demo dev`, and printing
history from the generated dev-upgrade-demo evidence on AlmaLinux.

## Repeat check

- Master: ok=31, changed=1, failed=0, unreachable=0, skipped=8.
- The only changed task saved a new local evidence file; no Helm mutation ran.
- Existing chart/tool files were unchanged. Secret generation and creation skipped.
- Runtime message remained `Rahmati task API - development`.
- Deployment readiness, Service HTTP from Master and Pod, Service DNS, protected
  CRUD, unauthorized write rejection, metrics and probe-task cleanup all passed.

## Actual upgrade

- Master: ok=32, changed=2, failed=0, unreachable=0, skipped=7.
- The Helm upgrade and local evidence save were the two changed tasks.
- Runtime message became `Rahmati task API - upgrade demonstration`.
- Image remained `ghcr.io/nasserrahmati1355/rahmati-task-api@sha256:6540caf9ee9b678ff4adff0466b1dcfdbe0a2912a44206d038cb7ad76c46e6e5`.
- Namespace `rahmati-app-dev`, Worker `rahmatik8sworker01`, application version
  `0.8.0`, Service ClusterIP `10.104.186.139` remained as reported.
- All runtime checks listed above passed again. Secret generation/creation skipped.

The student printed the actual Helm history:

```text
1 superseded Install complete
2 deployed Upgrade complete
```

Revision 1 is therefore the observed original configuration and the intended
rollback target. Rollback has not yet been executed in this evidence. Public
HTTPS, prod installation and observability remain pending. No credential is
recorded here; full generated evidence remains on the student's controller.

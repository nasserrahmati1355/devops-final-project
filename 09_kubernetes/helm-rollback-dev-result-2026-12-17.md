# Verified dev rollback - 2026-12-17

Evidence source: student-provided output of `bash run-app.sh rollback dev 1`.
Revision 1 had previously been observed as the original installed configuration;
revision 2 was deployed after the demonstration message upgrade.

- Selected revision values were read and their environment/image validated.
- Helm rollback completed and the actual Deployment rollout passed.
- Runtime message returned to `Rahmati task API - development`.
- Namespace: `rahmati-app-dev`; Worker: `rahmatik8sworker01`.
- Application version: `0.8.0`; Service ClusterIP: `10.104.186.139`.
- Image remained `ghcr.io/nasserrahmati1355/rahmati-task-api@sha256:6540caf9ee9b678ff4adff0466b1dcfdbe0a2912a44206d038cb7ad76c46e6e5`.
- HTTP probes configured and Deployment ready.
- Master-to-Service HTTP, Pod-to-Service HTTP and Service DNS passed.
- Unauthenticated write rejected; authenticated CRUD and metrics passed.
- The temporary verification task was removed. Existing Secret reused; credential
  generation and creation were skipped.
- Master recap: ok=34, changed=2, unreachable=0, failed=0, skipped=5.
- The changed tasks were Helm rollback and the new local evidence file.

The play successfully read history and saved generated evidence on AlmaLinux
under `06_ansible/artifacts/application/dev-rollback-TIMESTAMP.json`. The actual
history contents/new revision number were not printed in the supplied excerpt.
This verifies restoration of configuration, not restoration of task data: the
application intentionally uses ephemeral process memory.

The dev install/check/upgrade/rollback exercise is verified. Prod installation,
public HTTPS, observability and final submission material remain pending.

# Independent post-alert health check passed

Source: student-provided terminal from `bash run-monitoring.sh check` after
extracting monitoring-reliability-fix-0.12.1.zip. This is a transcription, not a
reconstructed runtime receipt. Public check UTC: 2026-12-17T20:25:23.044240+00:00.

- Dev/prod Prometheus targets up; TaskApiDown and TaskBacklogHigh loaded.
- Dashboard UID rahmati-task-api, datasource healthy, Grafana database ok.
- Public Grafana HTTPS passed; anonymous dashboard API access rejected.
- App HTTPS health, readiness, info, tasks, metrics, redirect and IP certificate
  validation all passed.
- Certificate SHA256 e99edd8e8232bb6fc580eda391534d4a504c694877bb009c7376db546877590d.
- API read retries: 0. Worker available memory: 981 MiB.
- Master: ok=13, changed=2, failed=0, unreachable=0, skipped=3.
- Worker: ok=9, changed=0, failed=0, unreachable=0, skipped=1.

Ordinary check skipped fault injection. Its old `Not run; use test-alerts after
install succeeds` message describes this invocation only. The earlier
[four alert events](alerts-observed-2026-12-17.json) are separate evidence: both
alerts fired and resolved, then the original command returned 1 during final
verification. That failure remains preserved. This independent successful check
confirms post-test health without repeating disruptions. No browser screenshot
has been supplied; no unchanged-run claim is inferred from these recaps.

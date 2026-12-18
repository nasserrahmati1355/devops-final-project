# Verified monitoring installation - 2026-12-17

Evidence source: student-provided complete output after the controlled Grafana
client-local pull and `bash run-monitoring.sh install`.

The canonical Grafana digest completed with `ctr images pull --local
--max-concurrent-downloads 1`; cached layers were reused, remaining content was
fetched and Linux amd64 unpack completed. The subsequent install skipped both
image downloads because their canonical references were cached. This confirms
recovery, not the root cause of the first timeout.

The Worker image's own promtool accepted configuration/rules. The Master workflow
installed monitoring and the ingress RBAC upgrade, then reported:

- Both application targets: dev=up and prod=up.
- Provisioned dashboard UID: `rahmati-task-api`.
- Grafana database: ok; authenticated datasource health: healthy.
- Rules loaded and checked: `TaskApiDown`, `TaskBacklogHigh`.
- Grafana public HTTPS passed; anonymous API access was rejected.
- Existing production application HTTPS health/readiness/info/tasks/metrics and
  HTTP redirect passed again with the same trusted IP certificate fingerprint.
- Public report time: `2026-12-17T20:03:54.357524+00:00`.
- Master recap: ok=13, changed=8, unreachable=0, failed=0, skipped=1.
- Worker recap: ok=9, changed=2, unreachable=0, failed=0, skipped=1.

Grafana URL: https://95.38.177.1/grafana/ . Username: admin. The private password
was saved outside the repository without logging its value. No credential is
recorded here. Full generated evidence remains under
`06_ansible/artifacts/monitoring/install-TIMESTAMP.json` on AlmaLinux.

Actual alert firing/resolution has not yet run: the supplied report explicitly
said `Not run; use test-alerts after install succeeds`. Browser visual inspection
has not been supplied; the dashboard/datasource were verified through authenticated
API checks. Health automation and final source/submission material remain pending.

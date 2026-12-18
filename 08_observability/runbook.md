# Application alert runbook

Environment is an alert label. Identify dev/prod before any action. Public prod
endpoint is https://95.38.177.1/health; dashboard is `/grafana/`. Keep generated
credentials and full Secret responses out of evidence. Use the existing scoped
SSH wrapper; the following kubectl commands run as root on the known Master with
`KUBECONFIG=/etc/kubernetes/admin.conf`.

## TaskApiDown - critical, 30-second hold

Meaning: the configured application metrics endpoint cannot be scraped. It can
indicate a stopped/unready Pod, empty Service endpoints, DNS/CNI failure or a
metrics-specific error; it is not by itself proof the entire cluster is down.

1. Check the alert environment and target in the dashboard/API; confirm the
   application's `/health` and `/metrics` rather than assume a network cause.
2. Read `kubectl -n rahmati-app-ENV get pods,svc,endpointslices -o wide`, then
   `describe deployment/task-api`, relevant Pod events and `logs deployment/task-api`.
3. Compare Ready status, image digest, configured secret reference and Worker
   placement. Never print the Secret value. Look for OOMKilled, ImagePullBackOff
   or empty endpoints before restarting anything.
4. If the intentional dev test was interrupted, restore only the owned dev app:

```bash
kubectl -n rahmati-app-dev scale deployment/task-api --replicas=1
kubectl -n rahmati-app-dev rollout status deployment/task-api --timeout=180s
```

5. Recheck monitoring with `bash run-monitoring.sh check` on AlmaLinux. Wait for
   `up=1` and alert resolution, and confirm public prod HTTPS separately.

## TaskBacklogHigh - warning, 30-second hold

Meaning: the application reports more than ten pending in-memory tasks. This is
an intentionally small lab threshold, not a production SLA. Check environment
and workload before changing it.

1. Compare pending-task panel, task count, request rate and latency. Read only
   the correct environment's tasks. Preserve unrelated tasks.
2. Determine whether tasks are real work or owned alert probes. Complete/delete
   real tasks only with the intended workflow; do not erase them to silence an
   alert. Probe cleanup deletes only IDs created by the same test run.
3. If a test was interrupted, inspect its output. A process-local list of probe
   IDs may be lost after a hard kill: identify probe titles before an explicit
   cleanup. Do not bulk-delete all dev tasks automatically.
4. After backlog is at most ten, wait for the next scrape/evaluation and record
   resolution. A Pod restart discards all tasks; use it only when that data loss
   is intentional, not as a backlog fix.

## Monitoring installation and access

Check `kubectl -n rahmati-app-prod get pods -o wide`; describe prometheus/grafana
Pods for resource/scheduling/image failures. Inspect their logs without credential
values. Prometheus and Grafana have limited RAM and ephemeral data, so retain
evidence before changing/replacing Pods. Do not increase VM size as a first step.

If Grafana works internally but public `/grafana/` fails, inspect its Ingress,
`rahmati-traefik` class, ingress role/status permissions and Traefik logs. Verify
the existing TLS certificate with the exported public cert. Do not disable TLS
validation to claim a fix. Keep the application `/health` route working.

For an authentication failure, use the local private password file. Avoid
recreating the immutable Secret or resetting passwords as an automatic recovery.
No external alert notifications are configured; prove state transitions through
Prometheus and the saved test evidence, not a claimed email/chat delivery.

## A final verification timeout after alerts resolve

Keep the alert transitions and the command's failed status separately. The
0.12.0 test observed both dev alerts firing/resolving, then timed out in the final
API check. Apply tooling 0.12.1 and run `bash run-monitoring.sh check` before
repeating fault injection. Inspect its named endpoint, GET retry count and Worker
available memory. A permanent HTTP401 or malformed response needs diagnosis, not
repeated authentication or a forced reinstall. Future runs preserve a Master
receipt and local `alert-attempt-TIMESTAMP.json` even if final checks fail.

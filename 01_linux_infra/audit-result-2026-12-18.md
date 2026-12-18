# Both-node audit and post-recovery health passed

Source: student terminal from run-audit.sh, current nodes/Pods tables, health check
and Git inspection. This is a transcribed summary; generated reports remain on
the controller. Health check time:2026-12-18T08:38:21Z, log
03_bash_automation/artifacts/health-20261218T083810Z-zsWFkV.log.

- Both node audits passed, including expected private/public interface addresses.
- Master recap: ok7, changed2, unreachable0, failed0.
- Worker recap: ok3, changed1, unreachable0, failed0.
- Updated audit reports, nodes/Pods tables and dev/prod Helm histories saved.
  Changes represent local report copies, not a base-node configuration change.
- Both v1.37.4 nodes Ready; InternalIPs10.20.30.100 and10.20.30.234.
- All15 listed Pods were1/1 Running. Dev/prod app, Prometheus, Grafana and ingress
  were on Worker, each with0 restarts but age16m: these are replacement Pods, not
  proof of uninterrupted process/data lifetime.
- Current normal health passed owned/ready/pinned prod Pod loopback checks and
  strict external HTTPS/certificate/IP/HTTP200/JSON checks. RESULT:PASS.
- Controller Git remained main tracking origin/main, with unstaged modifications
  and untracked project files. No new commit/branch/push was performed here.

## Restart evidence still requiring review

The same current table reported Master Flannel148 restarts (last79m ago), Worker
Flannel9 (last6m57s ago), kube-apiserver99 (last82m ago), controller-manager1 and
scheduler1 (both last11h ago). Other shown system Pods had0. These counts cannot
be omitted when assessing stability. Their relationship to the confirmed private
address outages has not yet been established. Inspect termination reasons and
previous container logs before attributing a cause or claiming a stable final run.
The later11:31:40Z monitoring recheck passed with zero retries and994 MiB available
Worker RAM. Previous Flannel log confirmed API Service timeout; the API tail
showed orderly shutdown but not its initiating cause. See
../08_observability/check-result-2026-12-18.md. No address-loss root cause or new
restart-counter stability sample is inferred.

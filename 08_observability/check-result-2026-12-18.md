# Monitoring check after Worker network recovery passed

Source: student terminal from `bash run-monitoring.sh check`. Public verification
UTC:2026-12-18T11:31:40.077051+00:00. This is a transcribed report, not a recreated
runtime receipt. Writable monitoring/app data may have restarted with replacement
Pods; no preservation of the earlier time series or tasks is claimed.

- Dev/prod targets up; TaskApiDown/TaskBacklogHigh loaded.
- Dashboard UIDrahmati-task-api present, datasource healthy, Grafana database ok.
- Grafana HTTPS passed; anonymous dashboard API access rejected.
- App health/readiness/info/tasks/metrics, HTTP redirect and TLS/IP checks passed.
- Certificate SHA256e99edd8e8232bb6fc580eda391534d4a504c694877bb009c7376db546877590d unchanged.
- API read retries0; Worker available memory994 MiB.
- Master recap:ok13, changed1, unreachable0, failed0, skipped3.
- Worker recap:ok9, changed0, unreachable0, failed0, skipped1.
- Only local evidence copy changed. Fault injection skipped; original four actual
  alert transitions remain separate evidence.

Prior Master Flannel log at07:18:19Z showed SubnetManager initialization failed:
Kubernetes Service10.96.0.1:443 timed out. This establishes that failure mechanism
for that attempt. The prior API tail at07:15:43-44Z showed endpoint reset and
orderly controller/listener shutdown, without its initiating cause. Neither log
proves why private IPv4 addresses disappeared or explains every historical restart.
No OOM diagnosis, root-cause repair or new restart-counter stability sample is inferred.

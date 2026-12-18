# Monitoring read/receipt correction - 0.12.1

The student's test produced actual firing and resolved events for both dev alerts.
The last resolution was at 2026-12-17T20:15:23.934515+00:00; the command failed about
eight seconds later in its final monitoring API check with only `timed out`.
The original error does not identify which API failed or establish its cause.
The four terminal events are preserved in `alerts-observed-2026-12-17.json` with
their real source and failed command status. They are not fabricated runtime receipts.

By that point the script had executed its own-task cleanup, verified empty dev,
restored dev to one replica and completed rollout before observing down-alert
resolution. The independent follow-up health check has now passed; see
[actual check evidence](check-result-2026-12-17.md). Recap
changed=0 counts completed Ansible tasks; it does not mean the failed test command
performed no dev mutations internally.

This patch changes only orchestration/checking, not Helm charts or image digests:

- GET requests use a 20-second socket timeout, up to three attempts, and two-second
  retry delays for transport failures and selected transient HTTP statuses.
- Authentication/other permanent HTTP failures and invalid JSON are not blindly
  retried. Errors name the safe endpoint without passwords, headers or query text.
- Initial readiness retries have a 120-second deadline between verification
  attempts; an attempt includes several individually bounded GETs and can extend
  beyond that deadline. Failing checks still fail the workflow.
- Future alert runs persist phase/events/cleanup flags atomically on the Master at
  `/opt/rahmati-devops/monitoring/0.12.0/alert-test-latest.json` as events occur.
- Ansible saves alert stdout/stderr/return code locally before asserting success,
  so a failed final check no longer prevents retaining the observed events.
- Future missing-image pulls use the client-local path demonstrated working on
  the Worker. Existing cached images are skipped; no daemon configuration changes.
- Reports include Worker available memory and GET retry counts for diagnosis.

Thirteen local tests passed, including transient recovery, bounded persistent
failure, no retry/credential echo for HTTP401, deadline behavior, and durable four-
event cleanup evidence surviving an injected final-check error. Existing promtool
configuration and virtual-time alert evaluation still pass. The student's later
run on Arvan also passed, with zero API read retries.

Copy the small overlay ZIP to `~/` on AlmaLinux, then:

```bash
cd ~
unzip -o monitoring-reliability-fix-0.12.1.zip
cd ~/devops-final-project/06_ansible
bash run-monitoring.sh check
```

Use this health check first; the two alert state transitions have already been
observed. If a check still fails, preserve the named endpoint and current memory
report; do not assume a larger timeout alone fixes a resource or service failure.
The same 0.12.0 remote directory is retained to update the existing installed tools.

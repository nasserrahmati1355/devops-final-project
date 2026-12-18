# Initial live audit attempt - partial result

Source: student-provided terminal after extracting delivery-review-stage-0.14.0.zip
and running run-audit.sh. No exact run timestamp was supplied. This document is
a transcription summary, not a copy of the actual generated audit files.

- Ansible syntax check passed.
- Master node audit passed; its report was saved under audit_output/.
- Worker SSH through the private ProxyCommand route timed out during banner
  exchange. No Worker audit was collected and the overall playbook did not pass.
- Master commands for nodes.txt, pods.txt, helm-history-dev.json and
  helm-history-prod.json succeeded and all four files were saved under
  09_kubernetes/kubectl_output/. Their actual contents were not included in the
  supplied terminal; no new readiness/history revision assertion is inferred.
- Master recap: ok7, changed4, unreachable0, failed0.
- Worker recap: ok0, changed0, unreachable1, failed0.

The student's surrounding shell used set-e, so git status and git diff were not
reached. No Git branch/commit/push was performed by that command group. Retain
the successful Master reports while diagnosing Worker reachability. The cause
of the SSH timeout is not established and is not assumed to match the earlier
Master private-address incident. No automatic network or SSH repair was applied.

## Subsequent reachability diagnostic

Student verified Master eth0 still has10.20.30.100/24 and the route to Worker
10.20.30.234 uses eth0/source10.20.30.100. A direct SSH-banner probe from Master
timed out after8 seconds (exit124). Authenticated node listing then showed Master
Ready and Worker NotReady. This narrows the problem beyond the controller's SSH
ProxyCommand alone. Worker interface/runtime/service state has not yet been read;
private-address loss is a hypothesis, not an established cause. Console inspection
is the next step. Current Worker audit/publication readiness remains blocked.

The later Worker console screenshot confirmed its runtime private IPv4 was absent
despite the generated static Address line. Reapplying eth0 restored10.20.30.234/24
and its direct Master route. See
../02_network_security/worker-private-ip-recovery-2026-12-18.md. Fresh audit,
cluster readiness and health verification remain pending after that recovery.

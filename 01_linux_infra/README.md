# Current node audit

On AlmaLinux, run `bash run-audit.sh` from `06_ansible/`. The wrapper unlocks the
existing key in its own temporary agent, uses the existing private Worker SSH
route and collects read-only reports. It does not apply Netplan, install packages,
scale workloads or restart services. Node reports are saved under `audit_output/`;
current nodes/pods tables and Helm histories under `09_kubernetes/kubectl_output/`.
Existing files at these fixed report names are refreshed; historical transcribed
incident/installation evidence is retained separately.

The audit reads OS, resource, route, interface, socket and service status. It
verifies this lab's expected addresses and reports a missing private IP as failure.
Nonzero node audit output is saved before the play fails. SSH-unreachable hosts
cannot supply an audit. Reports do not read kubeconfig contents, Secrets, process
environments, credentials or container logs. Review generated reports before Git
staging; they include infrastructure names and IPs already public in this project.

Expected audit exit: 0 pass, 1 failed check, 2 foreign host. Live execution of this
collector has now passed on both nodes; see audit-result-2026-12-18.md. The
post-recovery health and full monitoring checks also passed. Earlier failures
and historical restart counts are retained separately.

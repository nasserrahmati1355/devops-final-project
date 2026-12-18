# Lessons and remaining limitations

- Provider API behavior must be verified. This project encountered versioned
  list-shape differences, validation constraints and firewall readback changes.
  Pending mutation journals and read-only reconciliation prevented blind POST
  repetition. Mock success did not substitute for actual private traffic tests.
- Loss of the Master's runtime private IPv4 address caused real API timeouts
  while public app HTTPS remained healthy. Static Netplan and generated networkd
  configuration still existed. Reapplying only eth0 restored address, route and
  API readiness. The underlying reason for address loss remains unknown.
- Resource measurements avoided an unnecessary VM purchase. After monitoring,
  Worker reported981 MiB available; during the network incident Master reported
  1043 MiB. These are observations at those times, not capacity guarantees.
- Upstream packages/registry requests returned403 from the user's network.
  Alternate transport plus canonical digest/key verification allowed progress.
  A successful mirror download alone was insufficient: incomplete Docker-save
  image content had to be detected and replaced with verified complete archives.
- A temporary SSH agent must be available in the current shell; successful
  earlier login does not guarantee a later shell can use a protected key.
  Worker management through Master's private path avoids the unresolved public
  Worker SSH route. Source-IP changes require the scoped admin-access workflow.
- Both alerts really fired/resolved, then the first alert script's final API
  verification timed out. Preserving all four events and the failed return code,
  followed by an independent successful check, is more accurate than discarding
  evidence or calling the original command green. Later GET/receipt handling
  improves diagnostics; it does not establish the original timeout's cause.
- One app replica and memory-only tasks make this an inexpensive teaching lab.
  Restarts lose task data; it is not an HA or persistent production design.
  Grafana/Prometheus writable data is also temporary. No external alert delivery,
  database backup, unattended CD or GitOps reconciliation is claimed.
- API checks confirm Grafana dashboard configuration and auth behavior. A visual
  browser recording is still needed for the presentation. Earlier green CI
  proves its recorded commit, not later uncommitted ZIP overlays.

Next improvements after the assignment could include persistent storage, reduced
root SSH privilege, durable metrics, certificate rotation and automated deployment
approvals. These are future work, not implemented project features.

Post-recovery monitoring passed again at2026-12-18T11:31:40Z with zero retries,
both targets up and994 MiB available Worker memory. The previous Flannel log
proved a Kubernetes Service API timeout; the API tail showed orderly shutdown
without the initiating cause. No OOM or address-loss root cause is inferred.

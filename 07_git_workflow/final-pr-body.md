The deployed lab now has dev/prod Helm application releases, production HTTPS,
Prometheus/Grafana, two exercised alerts and Bash health automation. Bring their
source, bounded verification workflows, incident evidence and delivery guides
into the repository so the instructor can review the running system from source.

The API image and existing application behavior remain unchanged. CI now includes
the Bash health regression tests before its Docker tests. A read-only audit
collector saves node reports and current Kubernetes/Helm history separately.
An index reviewer checks source/report paths and known credential patterns before
publication; its stdlib tests are included in CI.

Validation: real dev install/check/upgrade/rollback and prod install passed;
public TLS/application checks passed; both dev alerts fired/resolved and a
separate post-test health check passed. After guarded recovery of a missing Master
private IPv4 address, both nodes/API readiness and the four-case live health
verification passed. Worker later lost its runtime private address too. Console
recovery was followed by successful both-node audits, both Ready/all15 Pods Running,
normal Pod/external health and full monitoring/TLS with zero read retries.
Original local suites total32 tests, plus6 new index checks.
The original failed alert/health attempts remain documented as failures.

Flannel's previous log shows API Service timeout; the API tail shows orderly
shutdown. The reason private addresses disappeared remains unknown; no root-cause
repair is claimed. This PR's checks and the recording link must be confirmed
before final submission. Task/monitoring data is ephemeral; no database,
HA, external alert receiver or automatic cluster deployment is claimed.

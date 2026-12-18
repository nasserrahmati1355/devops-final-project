# Local monitoring validation - 0.12.0

## Tooling 0.12.1 correction

Thirteen monitoring tests passed with warnings treated as errors: the original
eight plus five read-recovery/evidence regressions. They prove same-GET retry
after a transient timeout; three-attempt failure with a named endpoint; no
password/query/body echo or retries for HTTP401; readiness deadline behavior;
and atomic four-event/cleanup evidence surviving a final health-check exception.
Real promtool configuration/rule checks and virtual-time firing/resolution also
still pass. Ansible YAML/Jinja parsing is checked locally; actual Ansible and the
corrected endpoint checks must run on the student's AlmaLinux controller.

## Original 0.12.0 validation

Eight monitoring tests and fourteen HTTPS regression tests passed with Python
warnings treated as errors. Real Helm 4.3.3 rendered and schema-validated the
chart; tests checked pinned images, one replica per component, Worker placement,
768Mi combined memory limits, nonroot/read-only configuration, HTTP probes,
Secret references, public path/TLS and the two dev/prod scrape targets.

Official Windows Prometheus/promtool 3.17.0 archive SHA256 was independently
checked against the upstream GitHub release asset:
`855e5b8faef5b332da9ee49dd18cb14eaa8e215cdccf0a7e54c3f24cec39f3d9`.
The real promtool accepted configuration and both rules, then its virtual-time
rule test proved no early firing, dev firing after the 30-second hold and
resolution on recovery, while prod stayed healthy. This is local rule evaluation,
not evidence of actual alerts on Arvan.

Fixtures checked foreign-resource/credential refusal, dev-only firing-state
selection and cleanup/restoration after injected alert-wait failures. Ingress
regressions include real native Traefik + FastAPI trusted TLS/redirect testing
with the additional narrowly scoped Grafana status permission.

Python AST, Ansible YAML/Jinja and the Bash wrapper were parsed. Ansible itself
was not run on this Windows host; syntax is checked on AlmaLinux before SSH.
Grafana was not run locally. The actual play verifies image/readiness, target/rule
health, authenticated Grafana dashboard/datasource access and protected public
HTTPS. Runtime memory, Kubernetes image pulls/provisioning and real alert
firing/resolution remain pending the student's output.

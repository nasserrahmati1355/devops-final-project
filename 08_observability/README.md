# Application monitoring - tooling 0.12.1

Apply `monitoring-reliability-fix-0.12.1.zip` over the existing project before the
next check. [Patch notes](RELIABILITY_FIX_0.12.1.md) explain bounded GET recovery,
endpoint errors and durable event evidence. Charts/images remain unchanged.

Prerequisites: the existing 0.11.0 project, verified public HTTPS and both dev/prod
application releases. Worker reported 1229 MiB available RAM and 23G free disk.
This small overlay prepares Prometheus, Grafana, a provisioned dashboard and two
alert scenarios. Real installation has now passed; see
[installation evidence](install-result-2026-12-17.md). Both actual dev alert firing/
resolution transitions have now been observed, but the original test's final API
check timed out. The independent 0.12.1 follow-up check passed with zero API
retries and 981 MiB available Worker memory; see [post-test evidence](check-result-2026-12-17.md).
Events and the original failed return code remain preserved in
`alerts-observed-2026-12-17.json`; repeat fault injection was not needed.

The later [post-network-recovery check](check-result-2026-12-18.md) also passed:
both targets/Grafana/app HTTPS healthy, zero read retries and994 MiB available
Worker RAM. Original alert events remain separate; they were not replayed.

## First install

Transfer `monitoring-stage-0.12.0.zip` to `~/` on AlmaLinux:

```bash
cd ~
unzip -o monitoring-stage-0.12.0.zip
cd ~/devops-final-project/06_ansible
bash run-monitoring.sh install
```

The first run downloads about 607 MiB (637 million bytes) of checksum-pinned
Linux amd64 images to the Worker. Existing cached images are reused. Each pull
has a 15-minute deadline and the wrapper's private agent holds the key for two
hours. The ZIP contains source/configuration only, not these images. No new VM,
cloud load balancer, disk purchase, cloud API key or registry credential is needed.
The image's own promtool checks configuration/rules on the Worker before install.

The monitoring release uses the existing `rahmati-app-prod` namespace, so the
current namespace-scoped ingress controller can route Grafana. One Prometheus
and one Grafana Pod run on Worker; neither needs a Kubernetes service-account
token. Both use nonroot identities, read-only roots and memory/disk limits.

| Component | RAM request / limit | CPU request / limit | Temporary disk |
| --- | --- | --- | --- |
| Prometheus 3.17.0 | 96 / 256 MiB | 50m / 500m | emptyDir up to 1Gi |
| Grafana 13.4.0 | 128 / 512 MiB | 50m / 500m | emptyDir up to 512Mi |

Initial install requires at least 900 MiB currently available Worker RAM. Combined
memory limits are 768 MiB; usage is verified by real deployment, not guaranteed
by these limits alone. Prometheus keeps two hours of samples, caps retained block
size at 256MB, and bounds query concurrency/sample count. The additional WAL/head
data also uses its 1Gi temporary volume. Monitoring data and Grafana UI changes
are ephemeral across Pod replacement; configuration/dashboard sources and the
immutable credential Secret survive it. This is a small lab setup, not HA storage.

Ingress chart 0.11.1 adds permission to update the `grafana` Ingress status as well
as `task-api`, then monitoring creates its own Ingress at `/grafana`. This one-time
ingress upgrade may briefly restart the single ingress Pod. Production application
replicas/configuration/credential are not changed. Existing application HTTPS is
checked after deployment, along with Grafana TLS, health, login page and rejection
of anonymous dashboard API requests. Prometheus remains an internal ClusterIP.

## Grafana login

After the entire install succeeds, open:

**https://95.38.177.1/grafana/**

Username: `admin`. A random password is generated in the owned Kubernetes Secret
`grafana-admin`. Ansible stores it without logging at:

`~/.config/rahmati-devops-final/monitoring/grafana-password`

The file is mode 0600 in a mode-0700 directory outside the repository. Read it
locally to enter the browser login; do not include it in pasted output, commits,
screenshots or the final ZIP. Do not change this lab admin password in the UI
without also planning Secret rotation and verification: checks use the same
provisioned credential. The existing self-signed IP certificate is reused.

The default provisioned dashboard is **Rahmati Task API**, UID
`rahmati-task-api`, in folder **Rahmati lab**. It shows dev/prod target health,
pending tasks, request rate, p95 response latency and currently firing alerts.
The fixed datasource UID is `rahmati-prometheus`. The play verifies authenticated
dashboard access and datasource health without displaying the password.

## Checks and actual alert exercise

After install passes, recheck without replaying Helm changes:

```bash
bash run-monitoring.sh check
```

Rules cover both application environments:

- **TaskApiDown:** the configured metrics target is down for 30 seconds.
- **TaskBacklogHigh:** more than ten pending tasks for 30 seconds.

After verifying installation, intentionally exercise both on **empty dev**:

```bash
bash run-monitoring.sh test-alerts
```

The test refuses dev data/foreign ownership/nonstandard replicas. It creates
eleven uniquely named dev probe tasks, observes the backlog alert firing, removes
only its own task IDs and waits for resolution. It then scales the empty dev
Deployment to zero, observes the down alert firing, restores its original one
replica in a finally block, waits for rollout and resolution, and rechecks both
targets. Production is never scaled by this exercise. A forced kill/host failure
can bypass Python cleanup; the runbook has the exact restore command. Allow a few
minutes for scrape/evaluation/hold times. Never mark the alerts tested until real
firing and resolved events appear in saved evidence.

Prometheus evaluates the alerts; Grafana's provisioned dashboard displays firing
series. No external notification receiver, email or messaging account is configured.
This stage does not claim notification delivery. See [runbook.md](runbook.md).

Non-secret API checks, public checks and optional real alert events are saved in
`06_ansible/artifacts/monitoring/ACTION-TIMESTAMP.json`. Failed/pending releases
stop for inspection without force replacement, uninstall or blind replay. A
partially completed install can leave owned resources; preserve its output and
inspect them before recovery. Source files are not committed or pushed by this ZIP.

From tooling 0.12.1, alert stdout/stderr/return code are additionally saved as
`alert-attempt-TIMESTAMP.json` before success is asserted, including failures.
The Master writes its private latest phase/event/cleanup receipt as the test runs.
Ordinary `check` neither repeats alert injection nor scales an application.

References: [Prometheus alerts](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/),
[Grafana file provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/),
[datasource health API](https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/api-legacy/data_source/).

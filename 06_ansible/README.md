# Ansible automation

Version 0.7.3. Controller: student's AlmaLinux, Ansible core2.21.3 under Python3.12/pipx.

## Current state and next step (2026-12-17)

Both Kubernetes v1.37.4 nodes are Ready on their intended private IPs. All system
pods and Flannel are Running with zero restarts in student-supplied output.
The live smoke run passed both directions of PodIP HTTP, DNS, Service HTTP and
32KiB payloads, removed its temporary pods/services and saved local evidence.
Its only warning was the deprecated injected ansible_date_time fact, now replaced
with the source host's explicit ansible_facts reference. No repeat is required.
Follow [NETWORK_SMOKE.md](NETWORK_SMOKE.md) to reuse the existing verified Flannel
image and intentionally repeat cross-node HTTP, DNS and Service checks if needed.
The wrapper unlocks the project key for one temporary agent and uses the private
Worker management route. Public Worker connectivity remains unverified.

The sections below describe earlier completed stages. Do not run fresh-node
prepare/install plays on the initialized cluster.

## Historical stage: SSH node preflight

Read NODE_SETUP.md and run check_nodes.yml with inventory/hosts.yml. It verifies the
existing nodes without installing packages or changing host configuration. Public
SSH host-key verification remains enabled; no Arvan API key is used.

After reviewing successful checks, prepare_nodes.yml uses two roles:
- node_base: packages, swap, kernel modules, bridge/forwarding settings.
- container_runtime: installed-version containerd defaults, systemd cgroups and CRI checks.

Host preparation, pinned package installation, offline image staging and cluster
bootstrap are complete. Runtime/Kubernetes versions were selected from the actual
node preflight results before cluster creation.

## Existing cloud workflow

PROVISIONING.md documents discover.yml, infrastructure.yml, the custom arvan_infra
module, live provider response differences and precisely scoped recovery helpers.
The cloud network, firewalls and VMs already exist; do not replay obsolete recovery
helpers during normal node setup. Cloud commands require a locally supplied API key;
SSH node plays only use the student's passphrase-protected private key/agent.

All non-secret cloud settings live in vars/cloud.yml. Node addresses and SSH account
are in inventory/hosts.yml; role defaults describe base package/kernel requirements.
Never commit credentials, private SSH keys, raw server API objects or artifacts/.

## Validation

90 local tests passed (82 infrastructure regressions plus8 node-setup semantic tests),
with YAML/Jinja parsing. Runtime tests cover config v2/v3 rendering, cgroup/CRI checks,
disabled/unsupported settings, plugin failures and selective swap persistence.
Run on AlmaLinux using the Ansible pipx Python:

```bash
~/.local/share/pipx/venvs/ansible/bin/python -m unittest discover -s tests -v
```

Live node preparation and image preload both completed a repeat run with changed=0.
Keep their recaps, runtime checks and real cluster evidence for the final delivery.
# Kubernetes package and image staging

After the verified 0.4.0 host preparation, follow [KUBERNETES_SETUP.md](KUBERNETES_SETUP.md)
for the 0.5.0 pinned package installation and digest-verified offline image path.
No Arvan token is needed and no init/join or CNI deployment occurs in this stage.

# Cluster bootstrap stage 0.6.0

The seven core images and repeated imports are now verified on the real nodes.
Follow [CLUSTER_BOOTSTRAP.md](CLUSTER_BOOTSTRAP.md) to collect the two additional
Flannel images, then bootstrap the private-address cluster. No cloud token is
needed. This stage runs init/join; earlier fresh-node prep plays do not.

# Internal Helm application stage 0.10.0

The existing cluster and network smoke checks have passed, and the published app
image is available by digest. Run `bash run-app.sh install dev` for the first
internal deployment. The wrapper prepares pinned Helm, checks syntax and unlocks
only the existing local SSH key. It uses the Master's existing kubeconfig and
does not use a cloud token. See [HELM_DEPLOYMENT.md](../09_kubernetes/HELM_DEPLOYMENT.md)
for check, deliberate upgrade and rollback. These operations do not rerun fresh
node preparation, core-image preload or kubeadm bootstrap.

# Public HTTPS stage 0.11.0

After verified internal prod installation and the Worker image/port probe, run
`bash run-https.sh install`. It reuses the existing binary/cluster, installs the
small ingress release, enables production ingress with preserved values and
validates the public certificate and HTTP endpoints from AlmaLinux. See
[HTTPS_SETUP.md](../05_reverse_proxy/HTTPS_SETUP.md). `bash run-https.sh check`
rechecks the deployed configuration and public endpoint. No Arvan key is needed.

# Monitoring stage 0.12.0

Run `bash run-monitoring.sh install` after public HTTPS is verified. It downloads
only missing locked monitoring images to Worker, checks config with image-native
promtool, applies owned resources and verifies protected Grafana HTTPS access.
`check` is read-only for Helm; `test-alerts` intentionally tests and restores an
empty dev application. See [monitoring README](../08_observability/README.md).
Grafana credentials are stored without logging outside the Git project.

Tooling 0.12.1 adds bounded GET retries and endpoint diagnostics; future image
pulls use client-local mode. Alert attempts are saved before failure assertion,
and reports include Worker available memory and API retry count. After the
observed alert transitions and final-check timeout, apply the small reliability
overlay and run `bash run-monitoring.sh check` before any further fault injection.


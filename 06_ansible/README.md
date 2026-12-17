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


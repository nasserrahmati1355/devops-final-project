# Ubuntu node preparation

Current scope: fresh project Ubuntu nodes, before kubeadm installation. Both VMs
already exist. This workflow uses SSH from AlmaLinux, not the Arvan API. It does not
create cloud resources, change firewall rules, reset machines, disable SSH host-key
verification, create credentials or change the SSH account.

## Verified network evidence, 2026-12-08

Student verified root key login, interface/default routes, private TCP22 in both
directions, Worker-to-Master HTTP6443, and independent UDP8472 echo listeners in
both directions. Both UDP listeners terminated after one packet. The temporary
HTTP listener must be stopped with Ctrl+C. These are transport tests, not evidence
of installed Kubernetes, pod networking or application health.

## Inventory and controller

inventory/hosts.yml connects over verified public IPs with root, using
~/.ssh/devops-final-project. node_ip/peer_ip retain private addresses for checks and
future kubelet configuration. The private key is not copied to either VM or included
in the ZIP. If the controller SSH agent is not loaded:

```bash
eval "$(ssh-agent -s)"
ssh-add ~/.ssh/devops-final-project
```

Enter the existing local key passphrase. Both public host keys should already be
verified in this same AlmaLinux user's known_hosts from the successful manual logins.
If strict host-key checking fails, verify the fingerprint through the provider
console; do not set StrictHostKeyChecking=no.

## First run: read-only remote checks

```bash
cd ~/devops-final-project/06_ansible
ansible-playbook -i inventory/hosts.yml check_nodes.yml --syntax-check
ansible-playbook -i inventory/hosts.yml check_nodes.yml
```

Checks include hostname/OS/architecture/IP identity, 2 vCPU, practical memory budget,
absence of existing kubeadm configuration, conflicting runtime packages, private
peer TCP22, verified HTTPS to the official Ubuntu metadata URL, time synchronization
status and the current APT candidate for containerd. No apt update/install,
swap/sysctl/service change or Arvan API mutation is performed. Ansible creates its
normal temporary SSH/module files. Package names are read with dpkg-query so this
preflight does not need to install python3-apt.

Report the preflight summary and PLAY RECAP before host preparation. NTP status is
reported, not silently repaired. A containerd candidate may be absent if the image
has empty APT indexes; the preparation's apt update resolves that only after review.
This endpoint probe does not prove all configured APT mirrors, registries or future
Kubernetes repositories are accessible. Runtime/Kubernetes version compatibility
must be reviewed using the observed candidate before kubeadm installation; no
Kubernetes version or package repository is selected by this release.

## Second run: apply host preparation after reviewing checks

```bash
ansible-playbook -i inventory/hosts.yml prepare_nodes.yml --syntax-check
ansible-playbook -i inventory/hosts.yml prepare_nodes.yml
```

This rechecks identity before invoking two roles:

1. node_base installs base packages from the configured Ubuntu repositories,
   disables active swap, comments only active fstab swap entries with a backup,
   persists/loads overlay and br_netfilter, and persists/applies IPv4 forwarding and
   bridge netfilter settings. It does not run a system upgrade or reboot. Unknown
   systemd/zram swap configuration is not removed; recheck swap after future reboot.
2. container_runtime installs the Ubuntu containerd package, generates defaults from
   that installed binary, validates supported config v2/v3 plus enabled CRI/default
   runc, enables SystemdCgroup, backs up/replaces /etc/containerd/config.toml and
   enables/restarts the service if configuration changes. It verifies effective
   config and CRI plugin status. Different containerd.io/Docker/CRI-O packages or
   existing Kubernetes configs block preparation instead of being replaced.

Roles operate on dedicated fresh project nodes. Do not use them for a running
cluster or other container workloads. Existing containerd config is replaced by
validated generated defaults; this is not a merge with an unrelated custom runtime.
No kubeadm init/join, kubelet install, CNI, image pull, Kubernetes secret or cluster
credential is created here. A successful CRI plugin check is not a running cluster.
No new VM cost begins, though both already running VMs continue normal billing.

Rerun prepare_nodes.yml soon after successful first preparation and retain both
PLAY RECAPs as idempotence evidence. The second run should normally be unchanged;
APT-cache expiry or actual drift can legitimately cause changes. Do not rerun on a
node once kubeadm configuration exists; the fresh-node guard will stop it.
Use check_nodes.yml for initial read-only inspection rather than assuming a full
fresh-host --check simulation can execute commands from not-yet-installed packages.

## Validation

Local validation: 90 tests (82 infrastructure regression tests plus 8 node-setup
semantic tests) and YAML/Jinja parsing. Runtime tests cover containerd config v2/v3,
idempotent rendering, disabled CRI, unsupported runtime/config, wrong cgroup types,
plugin failures and selective persistent swap edits. No live Ansible host setup
has yet run; runtime installation and its idempotence remain to be verified.

Official references reviewed 2026-12-08:
- https://kubernetes.io/docs/setup/production-environment/container-runtimes/
- https://kubernetes.io/docs/setup/production-environment/tools/kubeadm/install-kubeadm/

Defaults follow the documented systemd-cgroup and CRI setup. Newer kubelets may
require RuntimeConfig support unavailable in older containerd releases, so the
eventual Kubernetes version must be selected compatibly with the observed runtime.

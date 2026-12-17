# Private-address kubeadm cluster bootstrap - 0.6.4

Update 2026-12-17: bootstrap succeeded on both nodes. Subsequent student kubectl
output shows both nodes Ready and all system/Flannel pods Running with zero
restarts. Continue with [NETWORK_SMOKE.md](NETWORK_SMOKE.md); the instructions
below document the completed bootstrap procedure.

SSH transport update: Worker now uses its private IP through the existing Master.
See PRIVATE_SSH.md and require both inventory hosts to return pong before running
bootstrap. All seven core and both Flannel archives were student-verified; no new
image collection is needed for this SSH-only inventory update.

## Starting point and scope

Student verified all seven core images on both nodes and a repeated preload with
`changed=0`, `unreachable=0`, `failed=0`, `skipped=7` for each. Ubuntu 24.04,
containerd 2.2.1 and pinned Kubernetes v1.37.4 packages are already installed.
The cluster bootstrap has now completed successfully on those nodes.

This stage prepares two additional pinned Flannel images, imports them on both
nodes, configures the preloaded sandbox image, initializes the master, joins the
worker, applies Flannel and waits for nodes/Flannel/CoreDNS readiness. It does not
create cloud resources, change cloud firewalls, install application/monitoring
workloads or reset/reinstall nodes. No Arvan API token is used.

Fixed lab configuration:

| Setting | Value |
| --- | --- |
| Control-plane endpoint | 10.20.30.100:6443 |
| Master node IP | 10.20.30.100 |
| Worker node IP | 10.20.30.234 |
| Pod network | 10.244.0.0/16 |
| Service network | 10.96.0.0/12 |
| Private interface / VXLAN | eth0 / UDP8472 |
| Kubernetes / sandbox | v1.37.4 / pause:3.10.2 |
| Flannel / CNI installer | v0.28.11 / v1.10.0-flannel1 |

The master public address is included in the API certificate SANs for a later
administration workflow; kubeadm and node InternalIPs use private addresses.
Master control-plane taints are retained. This is a two-node lab, not an HA setup.

## 1. Download the CNI assets on AlmaLinux

After unpacking `ansible-cluster-bootstrap-0.6.0.zip` into the home directory:

```bash
cd ~/devops-final-project/06_ansible
python3 collect_cluster_assets.py
python3 collect_cluster_assets.py --verify-only
```

No Docker, sudo, new credentials or additional Python packages are needed for
these two downloads. Parent image-index bytes from the official GHCR repository
are bundled and authenticated against the recorded image digests. The helper
selects Linux amd64 and downloads every config/layer through the already used
DaoCloud transport, verifying its digest and size. It reuses verified blob/cache
files on retry. The vendor manifest and image identities are locked in
`files/flannel-lock.json`. The modified vendor manifest adds `--iface=eth0` and
`imagePullPolicy: Never`; it retains upstream RBAC, pod-security and VXLAN setup.

Artifacts stay in `artifacts/cluster/images/` and are excluded from Git/ZIPs.
Do not delete the seven existing core archives or run the original fresh-node
preparation installer after the cluster has been initialized.

## 2. Syntax-check, then bootstrap on AlmaLinux

Keep the same terminal with the existing project's key loaded in ssh-agent.
If necessary, `ssh-add ~/.ssh/devops-final-project` unlocks the same local key;
the passphrase is not a guest account password.

```bash
bash run-cluster.sh bootstrap
```

The runner syntax-checks the playbook, unlocks/verifies the existing project key
in a dedicated agent and requires both nodes to return pong before the real run.
Only run bootstrap after the CNI bundle verification succeeds. The play verifies
the known node identity, eth0 address, installed kubeadm version, swap state, peer
transport, host loopback/bridge/portmap executables and all nine local images.
It sets containerd's sandbox to the already preloaded pause:3.10.2 and requires
healthy CRI/systemd cgroups. Existing unrelated containerd settings are preserved.

The installed kubeadm validates each generated config before init/join. Its
`imagePullPolicy: Never` and the preloaded canonical names avoid the blocked
official registry endpoints. The complete controller archives are checked before
CNI transfer. kubeadm may take several minutes; a healthy authenticated `/readyz`
is required before joining. Flannel, node Ready and CoreDNS rollouts each have a
bounded wait. Final assertions require exactly the two expected node names,
private InternalIPs and v1.37.4 kubelet versions.

## Ownership, reruns and partial failures

`/etc/kubernetes/rahmati-bootstrap.json` records intended project identity and
network/image settings before bootstrap. An existing cluster without this marker
or with different settings is rejected. The play never runs `kubeadm reset` or
performs implicit cluster upgrades. Runtime changes on an already initialized
node are refused. A partial init with a CA but no admin.conf stops for inspection.
If admin.conf exists, init is skipped and API health must still succeed. A worker
with kubelet.conf skips join. A partial kubeadm failure may need manual diagnosis;
file existence alone is not proof that initialization or join completed.

Once a full bootstrap succeeds, one repeated run can verify idempotence. It
should skip init/join, retain runtime config and import receipts, and apply an
unchanged CNI manifest. Fresh-node preparation plays deliberately stop afterward.
This workflow does not provide rollback/reset or automatic partial-state repair.

Join tokens have a 30-minute TTL. Token creation, join config and join output are
hidden from Ansible logs. The root-only join file is removed in an `always` block
and token revocation is attempted after the join attempt; TTL also bounds a token
if cleanup cannot reach the API. CA public-key pinning is mandatory. Admin and
super-admin kubeconfigs/private keys remain on the master; none is fetched into
the project tree. Do not paste kubeconfigs, private keys or join configs into chat.

## Evidence after success

On the master, via the established root SSH session:

```bash
kubectl --kubeconfig=/etc/kubernetes/admin.conf get nodes -o wide
kubectl --kubeconfig=/etc/kubernetes/admin.conf get pods -A -o wide
```

The expected nodes are Ready with private InternalIPs. Retain the Ansible recap
and these non-secret summaries for presentation. Cross-node pod traffic, DNS
queries, service access and the public HTTPS application still need separate
workload-level tests; rollout readiness alone does not prove those behaviors.

If bootstrap fails, send the task name and its sanitized error. For a hidden
kubeadm failure, inspect service state and recent kubelet logs on that node;
do not delete state or use reset blindly. Node debugging commands:

```bash
systemctl --no-pager --full status containerd kubelet
journalctl -u kubelet -n 60 --no-pager
```

Sources:
- https://kubernetes.io/docs/setup/production-environment/tools/kubeadm/create-cluster-kubeadm/
- https://kubernetes.io/docs/reference/config-api/kubeadm-config.v1beta4/
- https://github.com/containerd/containerd/blob/v2.2.1/docs/cri/config.md
- https://github.com/flannel-io/flannel/releases/tag/v0.28.11

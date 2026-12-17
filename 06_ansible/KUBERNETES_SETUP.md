# Kubernetes packages and offline image staging (0.5.3)

## 0.5.3: rebuild etcd independently of the Docker image store

The 0.5.2 live retry rejected the incomplete cached tar, but Docker then refused
the platform-specific export: `no suitable export target found`. No corrected
archive or successful import was established by that run.

0.5.3 bypasses Docker pull/tag/save for this etcd image. The bundled raw index in
`files/image-platform-indexes/` hashes to the official promotion digest
`sha256:6ecefbe2510c4a30573a62a4d6dd175acf881ca67003fcd91849a16df7a724d5`.
The helper rechecks that hash locally and selects the unique Linux amd64 child
`sha256:1f445fa5dd06b08f3c0cf9f46e2891e9bc66cbf7e0b9c66627c40658edf4bc98`.
It fetches that manifest, config and every layer directly from the same DaoCloud
registry, checking **each size and SHA256**. The public scoped authentication token
is obtained automatically, refreshed once per GET on HTTP 401, held only in memory and stripped on cross-host
redirects. HTTPS certificate verification stays enabled. No account login needed.

The complete single-platform OCI tar carries the canonical Kubernetes name.
It is checked before atomically replacing the old tar and updating its receipt.
Verified downloaded blobs are cached under `artifacts/kubernetes/images/_registry-blobs`
so interrupted downloads can be resumed on the next run. Only complete blobs
with the expected size and hash are reused. Existing valid six image archives
do not go through Docker or need downloading again.

On AlmaLinux after unpacking 0.5.3, run:

```bash
cd ~/devops-final-project/06_ansible
python3 collect_kubernetes_images.py --sudo-docker
python3 collect_kubernetes_images.py --verify-only
```

The flag is kept for compatibility with the other images. Rebuilding this etcd
tar itself uses Python 3.9+ standard library and HTTPS, without sudo/Docker. It
downloads the missing image content, so allow a few minutes and sufficient disk
space. If a request fails, keep the artifacts and report the error; confirmed
blobs survive retries. No Docker pruning, image deletion or package reinstall is
performed. After both commands succeed, run the existing preload playbook again.
Remote import and full live rebuild still require student verification.

Format/provenance references:
- https://github.com/opencontainers/image-spec/blob/main/image-index.md
- The exact official promotion-map URLs and commit in `files/kubernetes-image-lock.json`.

## Recover the incomplete etcd export seen with 0.5.1

Both Kubernetes package installations succeeded. The student then collected all
seven images. Six imported successfully on both nodes, but etcd-3.7.0-0 failed:
the exported tar itself lacked its amd64 config and numerous manifest layers.
Matching transport SHA256 did not establish archive completeness. It would be
incorrect to treat this as only an absent platform or an SSH transfer error.

0.5.2 validates the config, canonical tag, Linux amd64 platform, config digest
for OCI blob paths, and existence/readability of every Docker-manifest layer.
It applies these checks to old cached archives too. Docker exports explicitly
use `save --platform linux/amd64` (requires Docker API 1.48+). This controls the
export platform; the cause of the earlier incomplete Docker output is not yet
confirmed. If a rebuilt export is still incomplete, the helper stops without
replacing the previous tar/receipt or declaring success. Do not retry endlessly;
report that error for investigation. No Docker upgrade/prune occurs automatically.

On the AlmaLinux controller after unpacking 0.5.2:

```bash
cd ~/devops-final-project/06_ansible
python3 collect_kubernetes_images.py --sudo-docker
python3 collect_kubernetes_images.py --verify-only
```

The six complete cached archives are reused without a new pull/save. Only an
invalid archive is rebuilt. After **both commands succeed**, rerun:

```bash
ansible-playbook -i inventory/hosts.yml preload_kubernetes_images.yml --syntax-check
ansible-playbook -i inventory/hosts.yml preload_kubernetes_images.yml
```

Preloading now verifies the entire local bundle before any node image change,
uses a Linux amd64 local containerd import, and requires the exact `complete`
status token rather than accepting a substring of `incomplete`. Existing import
receipts keep successful imports unchanged; the failed etcd import has no success
receipt and is retried with the replacement tar. No package reinstall, reset or
image deletion is needed. The revised export/import still requires live evidence.

References:
- https://docs.docker.com/reference/cli/docker/image/save/
- https://github.com/containerd/containerd/blob/v2.2.1/cmd/ctr/commands/images/import.go

## Repair after the 0.5.0 source-format failure

The first live 0.5.0 install reached both nodes, wrote its key and source, then
failed because APT rejected the generated source line as malformed. No Kubernetes
packages were installed by that attempt. The package-facts error is a consequence
of the invalid APT source, not evidence that python3-apt is missing.

0.5.1 uses a shared source template with an actual trailing newline, and YAML
literal blocks for kubelet options and image receipts instead of newline escape
expressions. Before retrying installation after that failure, run:

```bash
cd ~/devops-final-project/06_ansible
ansible-playbook -i inventory/hosts.yml repair_kubernetes_source.yml --syntax-check
ansible-playbook -i inventory/hosts.yml repair_kubernetes_source.yml
ansible-playbook -i inventory/hosts.yml install_kubernetes.yml --syntax-check
ansible-playbook -i inventory/hosts.yml install_kubernetes.yml
```

The repair checks node identity and the expected project repository/key path,
backs up and replaces only `rahmati-kubernetes.list`, then runs read-only
`apt-cache policy kubeadm`. It does not need a functioning APT source parser
before the repair, install packages, change other sources or refresh indexes.
Repair is needed before the normal installer preflight, which itself uses APT.
On a fresh installation without this failure, skip the repair playbook.

## Verified before this stage

On 2026-12-10 both nodes completed `prepare_nodes.yml` with `changed=0`,
`failed=0`, `unreachable=0`. containerd is 2.2.1, CRI plugins are healthy and
systemd cgroups enabled. The worker's stalled apt-daily update was stopped for
the retry; restore its timer with `systemctl start apt-daily.timer`.

Both Arvan nodes and the AlmaLinux controller receive HTTP 403 from pkgs.k8s.io
and registry.k8s.io. The controller can reach the OpenSUSE Kubernetes release
key and has successfully pulled the official-digest-pinned pause:3.10 test image
through DaoCloud. This verifies that test image only, not the complete bundle.

## Scope and trust

No new VM, cloud API token, proxy or VPN is required. No Docker daemon mirror
setting is changed and no container is executed on the controller. Kubernetes
is pinned to v1.37.4 / Debian package version 1.37.4-1.1. APT uses the official
OpenSUSE-hosted Kubernetes repository over HTTPS with `signed-by` and the bundled
ASCII signing key. Its URL and SHA256 are in `files/kubernetes-key-provenance.json`.
Unsigned packages are not accepted. The dedicated index refresh does not refresh
every Ubuntu source and has network timeouts; normal APT locks still apply.

The image list comes from the exact installed kubeadm, not a hand-maintained
guess. `files/kubernetes-image-lock.json` snapshots the official Kubernetes
image promotion maps at the recorded Git commit. The helper accepts only the
seven expected components and locks core component tags to v1.37.4. DaoCloud
is a third-party transport mirror; Docker pulls by the **official digest**,
verifies content addressing, and the helper checks platform and RepoDigests.
No mutable mirror tag is trusted and no automatic alternate version is selected.
An unavailable locked image fails the workflow instead of selecting another.

## 1. Install packages, on the AlmaLinux controller

Keep the SSH agent containing the project's existing key available. Do not run
these plays with `--check` on fresh nodes: later checks need installed commands.

```bash
cd ~/devops-final-project/06_ansible
ansible-playbook -i inventory/hosts.yml install_kubernetes.yml --syntax-check
ansible-playbook -i inventory/hosts.yml install_kubernetes.yml
```

Both nodes must be the verified Ubuntu 24.04 fresh nodes. Any existing cluster
configuration or different Kubernetes package version stops the play. The role
does not upgrade or downgrade clusters. It holds kubeadm/kubelet/kubectl and sets
the kubelet private node IP. kubelet remains stopped until kubeadm configures it.
If both hosts succeed, the image requirements are saved on the controller in
`artifacts/kubernetes/required-images.json`. Do not manually edit them.

If APT reports a lock, inspect the owner. Do not delete lock files or kill package
installation processes blindly. The workflow does not disable automatic updates.
For diagnostics of this source alone (read-only):

```bash
ansible k8s -i inventory/hosts.yml -m ansible.builtin.uri \
  -a 'url=https://download.opensuse.org/repositories/isv:/kubernetes:/core:/stable:/v1.37/deb/Release.key timeout=20 status_code=200'
```

## 2. Collect images, on the AlmaLinux controller

Run as naser; sudo is used for Docker only, not for the Python helper or files.
Python 3.9+ standard library is sufficient. Allow several GB free space on the
controller and nodes. Each image download/export has a ten-minute timeout.

```bash
python3 collect_kubernetes_images.py --sudo-docker
```

The helper downloads all seven images as Linux amd64, applies canonical
registry.k8s.io tags and saves individual Docker archives. Archives are exported
atomically with SHA256 receipts. Verified cached archives are reused on retry;
failed downloads are not marked complete. No images are deleted. Only a fully
successful collection writes `artifacts/kubernetes/images/manifest.json`.

## 3. Transfer and import, on the AlmaLinux controller

```bash
ansible-playbook -i inventory/hosts.yml preload_kubernetes_images.yml --syntax-check
ansible-playbook -i inventory/hosts.yml preload_kubernetes_images.yml
```

Ansible transfers archives via the existing SSH connection, checks their SHA256,
and imports them in containerd's **k8s.io namespace** under canonical image names.
An import receipt plus the image's availability prevents unnecessary reimports.
Do not prune the controller archives or node images during cluster installation.
Remote staging is `/var/lib/rahmati-devops/images`.

The Docker export/import index representation can differ from the upstream
multi-platform index; provenance is checked at the digest-pinned Docker pull,
then archive bytes are checked across transfer. The local archive SHA256 is a
transfer-integrity record, not a replacement for the official image digest.

Repeat installation and preloading while these are still fresh nodes to collect
idempotence evidence. After init/join, fresh-node guards deliberately stop these
plays: they are not an upgrade or cluster maintenance workflow.

## Still pending

Successful package installation and preloading do **not** mean a working cluster.
Next stage must explicitly configure the containerd sandbox image to the required
pause version, configure kubeadm API/kubelet private IPs and certificates, then
init/join and deploy a compatible pinned CNI using eth0 for private node traffic.
CNI images are not part of this seven-image bundle. No init, join, reset, CNI,
public firewall widening, application or monitoring deployment happens here.

Sources:
- https://kubernetes.io/docs/setup/production-environment/tools/kubeadm/install-kubeadm/
- https://kubernetes.io/blog/2023/08/15/pkgs-k8s-io-introduction/
- https://github.com/kubernetes/k8s.io/tree/main/registry.k8s.io/images
- https://github.com/DaoCloud/public-image-mirror

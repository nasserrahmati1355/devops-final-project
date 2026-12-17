# Cross-node network verification - 0.7.3

Both Kubernetes v1.37.4 nodes were student-verified Ready on 2026-12-17, with
private InternalIPs and all system/Flannel pods Running with zero restarts.

Version 0.7.0 stopped before any smoke pods were created: the new BusyBox download
hit a mirror TLS handshake timeout. Its missing manifest was a consequence of that
failure. The student then executed the existing Flannel image on the Master and
confirmed nc, nslookup, sh, timeout, wc and wget are available; httpd is absent.

## Run without an image download

This test has now passed on the student's cluster. A repeat is optional. After
extracting ansible-network-smoke-0.7.3.zip on AlmaLinux, repeat with:

```bash
cd ~/devops-final-project/06_ansible
bash run-cluster.sh smoke
```

Do not run collect_smoke_assets.py for this workflow. That historical optional
collector and its unused lock are retained; no BusyBox archive is required.
No Arvan API key, Docker pull or package installation is involved.

The runner unlocks the existing SSH key once for its temporary agent and manages
the Worker over its private address through the Master. Host-key checks stay on.
It first verifies the already collected CNI archives with
collect_cluster_assets.py --verify-only. It reuses the Flannel image import,
restoring it only from that same checksum-verified archive if necessary, and
checks required applets on each node with a short-lived local container.
Keep the existing artifacts/cluster/images directory from bootstrap.

The first 0.7.1 run reached resource discovery after node staging and tool checks
passed. It stopped before probe creation because kubectl returned empty stdout
when all four reserved objects were absent. Version 0.7.2 normalizes only empty
or whitespace stdout from that successful query to items: []. Nonempty output
still must parse as JSON and pass the same ownership validation.
No manual namespace cleanup is required before retrying.

Two temporary unprivileged pods use ghcr.io/flannel-io/flannel:v0.28.11 with the
normal entrypoint overridden by a BusyBox shell. A persistent nc listener on 8080
executes a fixed HTTP responder with a ten-second connection timeout. It serves
only /index.html and /payload.txt; request paths never become filesystem paths.
The normal CNI DaemonSet is not edited. Pods use no service-account token, have
small resource limits, drop capabilities and use a read-only root filesystem.

The checks require:

- Both nodes Ready with the exact expected private IPs and Kubernetes version.
- One Ready overlay pod per node, with distinct addresses in 10.244.0.0/16.
- Kubernetes service DNS resolving to its actual Service ClusterIP from both pods.
- Direct PodIP HTTP in both directions with the destination-specific response.
- HTTP through each destination's ClusterIP Service DNS name.
- Complete 32KiB HTTP payload transfer across nodes in both directions.

After all checks pass, only the two owned probe pods and two owned ClusterIP
Services are deleted. The namespace and existing image remain for reuse.
Foreign reserved-name resources are rejected before overwrite/deletion. On
failure, the probes remain for diagnosis; a rerun first verifies ownership.

Non-secret evidence is saved on AlmaLinux in artifacts/smoke/network-check.json
only after checks and cleanup succeed. The student verified both-direction PodIP
HTTP, DNS, Service HTTP and full 32KiB payloads; cleanup and evidence writing
succeeded. The recap was Master ok=41, changed=5 and Worker ok=16, changed=0,
with failed=0 and unreachable=0 on both. The injected-fact deprecation warning
was fixed in 0.7.3 using the source host's explicit ansible_facts reference.
No repeat is needed for this compatibility fix. This workflow does not validate
public HTTPS or application health.

For diagnosis on the Master:

```bash
kubectl --kubeconfig=/etc/kubernetes/admin.conf -n devops-smoke get pods -o wide
kubectl --kubeconfig=/etc/kubernetes/admin.conf -n devops-smoke describe pods
```

Implementation references: [Flannel image build](https://github.com/flannel-io/flannel/blob/v0.28.11/images/Dockerfile),
[BusyBox netcat persistent server and exec](https://github.com/mirror/busybox/blob/master/networking/nc_bloaty.c).

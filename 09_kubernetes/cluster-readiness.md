# Student-observed cluster readiness — 2026-12-17

Bootstrap recap: Master ok=65 changed=14; Worker ok=57 changed=15.
Both reported failed=0 and unreachable=0.

The student's subsequent kubectl get nodes -o wide output reported:

| Node | Role | Status | Kubernetes | InternalIP | Runtime |
| --- | --- | --- | --- | --- | --- |
| rahmatik8smaster01 | control-plane | Ready | v1.37.4 | 10.20.30.100 | containerd 2.2.1 |
| rahmatik8sworker01 | worker | Ready | v1.37.4 | 10.20.30.234 | containerd 2.2.1 |

Both guests reported Ubuntu 24.04.4 LTS and kernel 6.8.0-138-generic.
Flannel ran one Ready pod on each node; kube-proxy likewise. The two CoreDNS pods
were both on the Master. etcd, API server, controller manager and scheduler were
Running on the Master. Every listed pod was 1/1 Ready with zero restarts.

This is a transcription of supplied output, not an independently executed remote
check. The next live test is 06_ansible/smoke_network.yml, which creates a probe
on each node to exercise actual overlay HTTP, Service routing and DNS. Public
HTTPS application access, Helm and monitoring remain unverified.

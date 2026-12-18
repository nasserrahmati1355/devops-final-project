# Architecture and design decisions

Student: naser rahmati. Public repository:
https://github.com/nasserrahmati1355/devops-final-project.

```mermaid
flowchart LR
    Browser[Browser / external HTTPS check] -->|443| Traefik
    Controller[AlmaLinux controller] -->|SSH key| Master
    Master -->|private SSH / API| Worker
    subgraph Arvan[Arvan Cloud - Bamdad]
        subgraph Master[Master 10.20.30.100]
            API[kubeadm control plane and etcd]
        end
        subgraph Worker[Worker 10.20.30.234 / public 95.38.177.1]
            Traefik[Traefik - host ports 80/443]
            Prod[Task API prod - ClusterIP]
            Dev[Task API dev - ClusterIP]
            Prom[Prometheus - ClusterIP]
            Grafana[Grafana - ClusterIP]
            Traefik -->|/| Prod
            Traefik -->|/grafana/| Grafana
            Prom -->|metrics| Prod
            Prom -->|metrics| Dev
            Grafana --> Prom
        end
    end
```

Two Ubuntu 24.04.4 VMs each have 2 vCPU, 2 GiB RAM and 30 GB disk. Master public
SSH is 95.38.186.205; Worker management uses private SSH through Master. The local
OpenSSH client authenticates each hop; no private key or agent is forwarded.
Both nodes run Kubernetes v1.37.4 via kubeadm and containerd 2.2.1. Flannel 0.28.11
uses private eth0 and VXLAN UDP8472. Pod CIDR10.244.0.0/16; Service CIDR10.96.0.0/12.
Cloud policy scopes private TCP/UDP to10.20.30.0/24 and admin SSH/API to the five
approved /32 addresses. Public HTTP/HTTPS terminate on Worker. No public etcd or
kubelet ports are intentionally opened. See 02_network_security for actual policy.

The production app is reachable at https://95.38.177.1/health. A generated
self-signed IP-SAN certificate is explicitly trusted and fingerprint-checked by
the verifiers. The key stays on Master and in its owned Kubernetes TLS Secret.
HTTP redirects to HTTPS. Grafana shares the same endpoint at /grafana/ and
requires login; Prometheus is internal. No paid load balancer or additional VM.

The original FastAPI task API exposes health/readiness, CRUD and Prometheus
metrics. Dev/prod have separate namespaces, ConfigMaps and immutable write-key
Secrets. Each has one Worker replica, Recreate updates, nonroot identity,
read-only root, probes and bounded resources. It uses in-memory state: replacement
loses tasks. No database, database backup, HA or persistent monitoring is claimed.
Prometheus samples and Grafana writable data use bounded emptyDir volumes.
Configuration and the provisioned dashboard are reproducible from source.

The image is digest-pinned to the published GHCR artifact. Registry tags, app
version0.8.0, tooling VERSION and chart versions are separate. Later tooling
versions do not change the already deployed app digest. Helm changes are explicit
controller operations. GitHub Actions tests PRs and publishes only tested main
pushes; there is no GitHub SSH secret or automatic cluster deployment.

Monitoring includes TaskApiDown and TaskBacklogHigh, with actual dev firing and
resolution evidence plus an independent post-test health pass. The Bash verifier
checks an owned ready prod Pod and external HTTPS, and has demonstrated nonzero
failure exits. The private-IP incident shows why external health and control-plane
availability are separate signals. See lessons_learned.md for limitations.

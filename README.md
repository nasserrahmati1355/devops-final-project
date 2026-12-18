# DevOps Final Project - naser rahmati

Independent DevOps bootcamp project. Assignment source: ../HW_Final_Project.pdf.
Current version: 0.14.1. Final submission directory/archive: rahmati_final_project.

Current recovery check (2026-12-18): both private addresses/SSH and node audits
passed; both nodes Ready and all15 listed Pods Running. Normal Pod/external
health passed at08:38:21Z. Full monitoring/TLS recheck passed at11:31:40Z with
zero retries and994 MiB available Worker RAM. Prior Flannel log showed API Service
timeout; API tail showed orderly shutdown without its initiating cause.
Address-loss cause remains unknown; historical restart counts are retained.
See08_observability/check-result-2026-12-18.md. New source PR/CI and recording pending.

## Verified state (through 2026-12-18)

- Two Ubuntu 24.04 Eco-Small4 VMs provisioned on Arvan Cloud Bamdad with Ansible.
- Dedicated private network and role-specific cloud firewalls created and checked.
- Root SSH key login and public/private interface/default routes checked by student.
- Private TCP22 tested in both directions; private TCP6443 Worker-to-Master tested.
- UDP8472 independently tested in both directions, with an echoed probe response.
- Containerd 2.2.1 and base prerequisites verified on both nodes; repeat run changed=0, failed=0.
- Digest-pinned pause test downloaded through DaoCloud on AlmaLinux after upstream HTTP 403.
- kubeadm/kubelet/kubectl v1.37.4 installed and held on both nodes; required image lists matched.
- All seven core images imported on both nodes; repeat preload completed changed=0, failed=0.
- Both Flannel archives and the locked manifest verified on the controller.
- Five-address cloud admin policy applied; Worker management through the Master's private route succeeded.
- kubeadm bootstrap completed on both nodes without failures or unreachable hosts.
- Both v1.37.4 nodes are Ready with InternalIPs 10.20.30.100 and 10.20.30.234.
- Flannel, CoreDNS and all other system pods are Running with zero restarts in the supplied output.
- Cross-node PodIP HTTP, cluster DNS, Service DNS/HTTP and 32KiB payload transfers passed in both directions.
- Smoke probe pods/services were removed after success; local network evidence was saved.
- Official Python 3.12-slim image was completely pulled on AlmaLinux by the pinned amd64 digest.
- FastAPI application, offline Docker build files and local verification script are prepared.
- Both Docker targets built on AlmaLinux; nine in-container API tests and final HTTP/HEALTHCHECK verification passed.
- Public repository nasserrahmati1355/devops-final-project created; PR #1 actually merged.
- PR tests and main tests/publication succeeded; the digest-pinned image was published to GHCR.
- Published image completely pulled on AlmaLinux; completed node/containerd pull also supplied.
- A verified Helm 4.3.3 bundle, dev/prod chart and bounded deployment/HTTP verification workflow are prepared.
- Dev Helm installation passed on the real cluster: Worker Deployment ready, Service/DNS/HTTP/authenticated CRUD/metrics verified.
- Dev repeat check passed; actual Helm upgrade passed with the demonstration message and the same image digest. Upgrade history recorded revision 1 superseded and revision 2 deployed.
- Subsequent rollback to original revision 1 configuration passed; development message restored and all runtime checks passed again.
- Internal prod installation passed on the same Worker with its own namespace/credential; production message and all runtime checks verified.
- Traefik digest-pinned image pulled completely on Worker; TCP80/443 host-listener and cluster IngressClass checks were empty.
- HTTPS ingress chart, owned IP certificate workflow and external TLS verification are prepared and locally tested.
- Production HTTPS https://95.38.177.1 verified from AlmaLinux: trusted IP certificate, redirect, health/readiness/info/tasks/metrics all passed.
- Monitoring installed: both application targets up, dashboard/datasource healthy, Grafana HTTPS verified and anonymous API access rejected.
- Both actual dev alerts fired and resolved; their original command's final API check timed out. The independent 0.12.1 follow-up passed, with both targets healthy, zero API retries and 981MiB available Worker memory.
- Master runtime private IPv4 was restored with guarded eth0 reconfiguration; API readiness and both nodes passed.
- Live Bash verification passed normal health, both deliberate failure/exit1 cases and final normal health again.
- Both-node audit and post-recovery monitoring/health passed. Latest source PR/CI, recording and final named ZIP remain pending.

## Current publication review stage

The [live health verification](03_bash_automation/health-result-2026-12-18.md)
passed. Both-node audit and post-recovery monitoring also passed. Apply
`publication-review-0.14.1.zip`, create the reviewed feature branch, stage intended
files and run the read-only index check before committing:

```bash
cd ~/devops-final-project
python3 07_git_workflow/review_staged.py
```

Cloud lifecycle remains in 06_ansible/PROVISIONING.md. Node preparation is a separate
SSH workflow; no Arvan API key is needed. Keep private keys, account credentials,
full server API responses and generated artifacts out of Git and submission files.
The smoke test reuses the existing verified Flannel archive/image and needs no new
image download. The earlier BusyBox collector is no longer part of this workflow.
The application image is already published; no local rebuild is required.
Follow [09_kubernetes/HELM_DEPLOYMENT.md](09_kubernetes/HELM_DEPLOYMENT.md) for
the initial internal release, protected CRUD checks and upgrade/rollback exercise.
For the new stage, follow [05_reverse_proxy/HTTPS_SETUP.md](05_reverse_proxy/HTTPS_SETUP.md).
The existing Helm binary, kubeconfig and already pulled images are reused. The
small overlay adds one ingress Pod on the Worker and an IP certificate without
an additional VM or cloud load balancer. See the actual
[public HTTPS evidence](05_reverse_proxy/https-result-2026-12-17.md).
For monitoring, follow [08_observability/README.md](08_observability/README.md).
Its first Worker image download is about 607MiB. Grafana uses the same HTTPS IP
under `/grafana/` with a generated password saved privately outside the repository.

## Delivery structure

00_team: student details and real work log.
01_linux_infra: current inventory, bounded read-only audit collector and incident index.
02_network_security: network policy and troubleshooting evidence.
03_bash_automation: Bash Pod/external HTTPS health checks, nonzero failure codes and real-run verification workflow; no database backup applies.
04_application: FastAPI task API, metrics, offline Docker build and local verification.
05_reverse_proxy: deployed Helm ingress chart, owned TLS workflow and verified external HTTPS checks.
06_ansible: cloud provisioning, host preparation, pinned Kubernetes packages and verified offline image staging.
07_git_workflow: pinned CLI, selected-account session and real branch/merged-PR workflow.
08_observability: deployed Prometheus/Grafana, real firing/resolution for both alerts and independent successful post-test health confirmation.
09_kubernetes: kubeadm/CNI evidence; dev/prod Helm chart, locked tool bundle and verification workflow.
10_cicd_gitops: tested publication guards, real green CI and digest-pinned image publication evidence.
11_documentation: final architecture, deployment guide, lessons learned and demo.

Final delivery requires a working Arvan Kubernetes deployment, HTTPS /health from
outside the VMs, meaningful evidence of install/upgrade/rollback and idempotence,
and the assignment's documentation/video. Do not mark future work as completed.

Start with [architecture](11_documentation/architecture.md),
[deployment guide](11_documentation/deployment_guide.md),
[submission status](11_documentation/submission_checklist.md) and
[recording/class outline](11_documentation/demo_guide.md).
The current stage ZIP is not the final rahmati_final_project.zip.

# DevOps Final Project - naser rahmati

Independent DevOps bootcamp project. Assignment source: ../HW_Final_Project.pdf.
Current version: 0.9.0. Final submission directory/archive: rahmati_final_project.

## Verified state (2026-12-17)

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
- GitHub CLI/account isolation, local branch preparation and the CI workflow are prepared; actual login/repository/CI remain pending.
- Registry push, Helm deployment, observability, CI, public HTTPS and final demo remain pending.

## Current GitHub and CI stage

After extracting github-ci-stage-0.9.0.zip into the existing project on AlmaLinux,
run as naser to authenticate the selected account:

```bash
cd ~/devops-final-project
python3 07_git_workflow/github.py login
```

Cloud lifecycle remains in 06_ansible/PROVISIONING.md. Node preparation is a separate
SSH workflow; no Arvan API key is needed. Keep private keys, account credentials,
full server API responses and generated artifacts out of Git and submission files.
The smoke test reuses the existing verified Flannel archive/image and needs no new
image download. The earlier BusyBox collector is no longer part of this workflow.
The local Docker application check is complete; no rebuild is required for this
GitHub-only stage. See [07_git_workflow/README.md](07_git_workflow/README.md) for
the isolated account session, real feature branch/PR plan and publication flow.
Next milestones: actual repository/CI/registry, Helm deployment and public HTTPS.

## Delivery structure

00_team: student details and real work log.
01_linux_infra: server inventory/audit evidence.
02_network_security: network policy and troubleshooting evidence.
03_bash_automation: planned health/backup scripts.
04_application: FastAPI task API, metrics, offline Docker build and local verification.
05_reverse_proxy: planned ingress/TLS configuration.
06_ansible: cloud provisioning, host preparation, pinned Kubernetes packages and verified offline image staging.
07_git_workflow: pinned CLI, selected-account session and local feature-branch preparation; real GitHub evidence pending.
08_observability: planned Prometheus/Grafana, two tested alerts and runbook.
09_kubernetes: kubeadm/CNI readiness evidence; Helm chart with dev/prod values remains pending.
10_cicd_gitops: tested publication guards and configured build/push pipeline; real GitHub run still pending.
11_documentation: final architecture, deployment guide, lessons learned and demo.

Final delivery requires a working Arvan Kubernetes deployment, HTTPS /health from
outside the VMs, meaningful evidence of install/upgrade/rollback and idempotence,
and the assignment's documentation/video. Do not mark future work as completed.

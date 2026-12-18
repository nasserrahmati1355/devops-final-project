# Server inventory

Current status through 2026-12-18: both v1.37.4 nodes Ready, application dev/prod,
HTTPS and monitoring verified. Private TCP/UDP and overlay network checks passed.
Master lost its runtime private IPv4 and was recovered by guarded reconfiguration;
API readiness and the later four-case health verifier passed. See troubleshooting.md.

| Name | Role | AZ | Flavor | OS | Public IP | Private IP |
| --- | --- | --- | --- | --- | --- | --- |
| rahmatik8smaster01 | control-plane | ir-thr-ba1 | eco-2-2-0 | Ubuntu 24.04 | 95.38.186.205 | 10.20.30.100 |
| rahmatik8sworker01 | worker | ir-thr-ba1 | eco-2-2-0 | Ubuntu 24.04 | 95.38.177.1 | 10.20.30.234 |

Master ID: 58fea778-f482-411a-95c7-3235c95185db.
Worker ID: cb1bf074-8fed-40e4-b308-a05b4abc2691.
Private network ID: bad20ad9-659a-4443-8375-2a1ff6c26b4c, subnet 10.20.30.0/24.
Master firewall: 843702d6-7635-4602-910d-c3bec25865fe.
Worker firewall: f70e2e84-5097-4358-93df-85c4ede344f3.
SSH user: root. SSH alias: devopsfinalproject, original key material.
Local key path: ~/.ssh/devops-final-project, passphrase-protected, kept on AlmaLinux.
Both nodes: eth0 private, eth1 public/default route.
Master public gateway: 95.38.186.1; Worker public gateway: 95.38.176.1.
Each VM: 2 vCPU, 2 GiB RAM, 30 GB SSD. Both running VMs incur charges.

Keep generated state and sanitized inventory locally. Do not commit API keys,
private SSH keys or full API server objects (may contain passwords).

## Verified update 2026-12-08

Historical checkpoint: both public root key logins and routes were working. Private TCP22 was verified in
both directions; TCP6443 from Worker to Master returned HTTP200 using a temporary
private-bound test listener. UDP8472 echo probes independently succeeded in both
directions. This supersedes earlier unresolved TCP notes. Base/CRI node preparation,
Kubernetes/CNI and application health remain pending; API presence is not a cluster.

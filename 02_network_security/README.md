# Project network and access policy

Configuration: ../06_ansible/vars/cloud.yml. Provisioning: ../06_ansible/PROVISIONING.md.

Provisioned node network: 10.20.30.0/24, name rahmati-devops-private. Provider DHCP
is enabled; the inspected Master Netplan private address is static. No private
default gateway; public eth1 supplies internet routing.
Reserved for kubeadm: pod CIDR 10.244.0.0/16, service CIDR 10.96.0.0/12.

Admin IPv4 /32s authorized by the student:
51.81.168.118, 77.237.76.83, 91.92.130.250, 93.118.140.167, 147.135.40.97.

- TCP 22: both nodes, admin addresses only.
- TCP 6443: master, admin addresses only.
- TCP 80/443: worker, internet IPv4.
- Explicit private TCP/UDP port-range ingress from trusted node subnet, both nodes.
- All IPv4 egress: both nodes for packages/images.
- Public IPv6: disabled. No public etcd, kubelet or NodePort rule.

Dedicated firewalls: rahmati-devops-master and rahmati-devops-worker.
Do not modify Default/CDN firewalls. SSH key: devops-final-project, passphrase protected;
private key stays on the student's AlmaLinux controller and is loaded into ssh-agent.
API key is a server/account credential supplied locally, never saved in project configuration.

Current status: cloud resources/admin policy were applied and API-verified. Real
private TCP/UDP and later overlay/DNS/Service tests passed. Worker is managed
through Master's private route; public Worker SSH remains unresolved. Historical
checkpoints below retain their original status. See private-ip-recovery-2026-12-18.md
for the later runtime address incident.

Current VM SSH alias (0.3.9): devopsfinalproject, using the same existing key material and expected fingerprint. Local private/public paths remain ~/.ssh/devops-final-project and ~/.ssh/devops-final-project.pub. Keep the original cloud alias as well.

## 0.3.13 explicit private TCP/UDP policy; transport verification pending

Both VMs were successfully provisioned and the student verified root SSH through
public IPs. Routes/private addresses are correct. Master has an ARP neighbor for
Worker, but private ping and TCP22 time out in both directions. Worker sshd listens
on 0.0.0.0:22 and UFW is inactive. These observations implicate cloud filtering;
they do not exclude every possible host/network cause.

The earlier assumption that provider readback protocol "0" means effective ANY
transport was not established. It is removed: string/integer zero stays protocol 0
and cannot satisfy desired ANY/TCP/UDP. This supersedes the 0.3.8 equivalence assumption.
Both role policies now require explicit IPv4 INGRESS TCP and UDP, ports 1-65535,
source 10.20.30.0/24 only. Admin/public rules stay unchanged. The exact existing
private protocol-0 rule is tolerated as a legacy rule but is neither recreated nor
counted toward TCP/UDP requirements. Public protocol-0 ingress is rejected.
No old rule is automatically deleted. Blank default egress retains its existing
ANY interpretation. The firewall request-format marker changes to private-tcp-udp-v2.

Run `bash run-infra.sh plan` from the AlmaLinux controller. Expected cloud delta:
add 2 firewall rules to each role firewall, no VM/network creation. Review the hash
before apply. No recovery helper is needed after the previously successful provisioning.
74 local tests passed, including exact four-rule migration on existing VMs, rejection
of public protocol-0 ingress, idempotence and source/port scopes. Live rule acceptance
and private TCP/UDP enforcement are still pending; local mocks do not prove connectivity.

After apply verify private TCP22 in both directions. ICMP is not added by this patch,
so ping is not the acceptance test for these transport rules. Validate UDP separately
before the planned VXLAN-based pod network; IP-in-IP/GRE and other CNI modes would
need separate explicit rules and review. Do not install kubeadm until node connectivity
is verified. Keep public SSH sessions/host-key verification intact.

## 0.3.15 transport port-range readback (2026-12-07)

User confirmed rule5dec7f2e-cb92-4fd4-920f-4dd914889096 matches the accepted Master
TCP1-65535 request but reads back as TCP0-0. Worker-to-Master private TCP22 returned
exit0; a temporary HTTP listener bound to 10.20.30.100:6443 returned HTTP200 from
Worker. Thus these two TCP ports are empirically working. This is not a complete
all-port test, and UDP/reverse-direction transport is still unverified.

TCP/UDP0-0 readback now canonicalizes to the requested unrestricted1-65535 range.
Restricted-port rules remain distinct, and protocol0 is still NOT ANY/TCP/UDP.
The simulated provider collapses full ranges to0-0 so tests match observed wire
shape. A range-normalized public/admin rule cannot match expected SSH22 permission.
The same UDP encoding is anticipated, not a live UDP connectivity guarantee; test
UDP separately before selecting/installing a VXLAN pod network.

Expected current plan: add1 rule to Master (UDP), add2 to Worker (TCP/UDP), no VM or
network operations. The existing matching TCP receipt is reconciled in verified
apply, without resubmitting its rule. Do not rerun replay/recovery helpers.
82 local tests passed, including the exact current Master receipt/readback shape,
three-rule-only remaining migration, transport range normalization and restricted
admin-port separation. Live acceptance of remaining rules is pending.
Stop the temporary Python HTTP server on Master with Ctrl+C before kubeadm setup.

## Verified update 2026-12-08

Explicit private TCP/UDP cloud rules were applied successfully. Student verified
private TCP22 in both directions, Worker-to-Master TCP6443 HTTP200 and independent
UDP8472 echo probes both ways. No ICMP rule was added; ping is not the transport
acceptance test for this policy. Both echo servers exit after one packet. Stop the
temporary HTTP test listener on Master before preparing kubeadm.
# 0.6.1 pending admin address addition

147.135.40.97/32 was authorized as a fifth admin address after the student's
controller egress changed. All four original /32s are preserved. Desired scope:
SSH22 on both nodes and API6443 on Master only. The project config is updated;
actual cloud plan/apply and connectivity from the new address are still pending.
See ../06_ansible/ACCESS_UPDATE.md. Bootstrap has not run yet because Worker SSH
timed out; Master key login succeeded after ssh-agent was reloaded.

# 0.6.3 management connectivity evidence

New-address admin rules were successfully applied and API-verified. Master's
observed SSH source is 77.237.76.83; controller HTTP egress alone is not a reliable
SSH source indicator. Worker public SSH remains unverified/timed out. Master to
Worker private TCP22 succeeded. See ../06_ansible/PRIVATE_SSH.md for the prepared
private management route, whose nested SSH login still needs testing.


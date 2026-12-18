# Master private-address loss and recovery - 2026-12-18

Evidence source: student-provided terminal output. No exact recovery timestamp
was supplied; no reconstructed runtime receipt is claimed.

## Symptom and diagnosis

The first live `bash run-health.sh verify` stopped in its normal-health case:
the Master-side kubectl deployment read timed out after 25 seconds. External
production HTTPS, certificate validation and expected health JSON passed.
Log on the controller: `03_bash_automation/artifacts/health-20261218T071304Z-y0ipsF.log`.
The first health case reported UTC 2026-12-18T07:13:12Z. Negative test cases were
not reached and this invocation was not successful.

Master load was low, available memory 1043 MiB and root disk had 23G free.
Containerd/kubelet were active; kube-apiserver listened on port 6443. The private
address 10.20.30.100 was absent, so its route incorrectly used the public default
gateway through eth1. A direct private-IP request timed out, while a TLS-validated
request to the same API through loopback returned HTTP200 and `ok`.

The eth0 link was present/up with expected MAC fa:16:3e:03:88:7a. Netplan already
contained the static address 10.20.30.100/24. Networkd reported the interface
degraded, with only link-local IPv6. This establishes a missing runtime IPv4
address, not the cause of its disappearance. No DHCP failure is inferred.
The diagnostic crictl command was unavailable; it supplied no container evidence.

## Recovery and verified result

After checking the interface MAC and the exact generated configuration line
`Address=10.20.30.100/24` in `/run/systemd/network/10-netplan-eth0.network`, the
student ran `timeout 15 networkctl reconfigure eth0`.

- eth0 regained 10.20.30.100/24 with preferred/valid lifetime forever.
- `ip route get 10.20.30.100` returned a local route through lo, source 10.20.30.100.
- Authenticated API `/readyz?verbose` passed every listed check, including etcd
  and etcd-readiness, ending `readyz check passed`.
- Both rahmatik8smaster01 and rahmatik8sworker01 were Ready, version v1.37.4,
  InternalIPs 10.20.30.100 and 10.20.30.234, containerd 2.2.1.

The command reapplied the existing private-interface configuration without
rewriting Netplan, restarting networkd, or changing public-interface settings.
No VM resize, cluster reset, service restart or TLS bypass was used.

## Remaining verification

The subsequent `bash run-health.sh verify` passed all four cases; see
[live health evidence](../03_bash_automation/health-result-2026-12-18.md). The
original failed invocation remains failed even after recovery.
The reason the runtime address disappeared remains unknown; investigate networkd
logs or later recurrence before assigning a cause. Health automation continues
to report failures and does not silently repair network configuration.

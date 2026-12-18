# Worker private-address recovery - 2026-12-18

Source: student-provided console screenshot. No exact recovery time was supplied;
this is a transcription, not a runtime log.

After the initial audit's Worker SSH timeout, Master still had its correct
private address/route, but a direct SSH-banner probe to10.20.30.234 timed out
(exit124), and kubectl showed Master Ready, Worker NotReady. The earlier successful
health verification was therefore not treated as a current readiness guarantee.

The student obtained console access to rahmatik8sworker01. The first
`ip -4 -brief address show dev eth0` displayed no IPv4 address. The generated
networkd file contained `Address=10.20.30.234/24`. After
`networkctl reconfigure eth0`, the console showed:

```text
eth0 UP 10.20.30.234/24
10.20.30.100 dev eth0 src 10.20.30.234 uid 0
```

This confirms the private IPv4 was missing at runtime despite a saved static
configuration and that reapplying eth0 restored the address and direct private
route. The screenshot does not prove kubelet readiness, SSH recovery or application
health; those must be checked from AlmaLinux next. It also does not identify why
the runtime address disappeared. The same symptom occurred earlier on Master,
but a common underlying cause is not established. No full network restart,
VM rebuild or cluster reset was used by the displayed commands.

## Later controller verification

The later student run passed both-node audits, restored Worker private SSH,
reported both nodes Ready/all listed Pods Running, and passed normal Pod/external
health at08:38:21Z. See ../01_linux_infra/audit-result-2026-12-18.md. High historical
Flannel/API restart counts were also shown and require review; current health does
not establish their cause or rule out recurrence of the address issue.

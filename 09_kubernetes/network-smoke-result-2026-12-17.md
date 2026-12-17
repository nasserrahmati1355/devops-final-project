# Network smoke result - 2026-12-17

Source: the student's supplied final output from run-cluster.sh smoke, version
0.7.2. This is a record of observed output, not an assistant-run remote test.

The play reported success for both directions of overlay PodIP HTTP, cluster DNS,
DNS-based ClusterIP Service routing and complete 32KiB HTTP payload transfers.
It removed the two owned probe pods and two owned Services, retained the owned
namespace, and saved artifacts/smoke/network-check.json on the AlmaLinux controller.
The JSON file remains on that controller; its full contents were not supplied.

| Host | ok | changed | unreachable | failed | skipped |
| --- | --- | --- | --- | --- | --- |
| rahmatik8smaster01 | 41 | 5 | 0 | 0 | 3 |
| rahmatik8sworker01 | 16 | 0 | 0 | 0 | 1 |

Ansible emitted a deprecation warning for injected ansible_date_time during
evidence writing. The write succeeded. Version 0.7.3 reads the source host's
explicit ansible_facts date_time instead, including when copying to localhost.
No diagnostic rerun is needed just for this compatibility change.

Kubernetes readiness and the cross-node network milestone are complete. Public
application HTTPS, Helm lifecycle, observability, registry push and CI remain
unverified and require their own implementation and evidence.

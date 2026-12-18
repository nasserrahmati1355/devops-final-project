# Local Helm-stage validation - tooling 0.10.1

Executed locally on Windows with Python 3.13 and the official checksum-verified
Windows Helm 4.3.3 executable. The delivery targets Linux amd64; the Linux archive
and extracted executable were both independently hash-checked. Release checksum
and the get.helm.sh checksum endpoint agreed. No remote cluster mutation occurred
during these tests.

Thirteen tests passed with Python warnings treated as errors:

- Real Helm lint/template for dev and prod; appropriate environment/task limits.
- Actual rendered digest, one replica, Worker selector, nonroot/read-only runtime,
  resource budget, Secret reference and all three HTTP probes.
- Config-only upgrade changes the pod checksum while preserving the image.
- Optional TLS Ingress renders with and without a DNS host.
- Helm rejects extra secret values, multiple replicas, malformed digest, invalid
  environment/capacity and a foreign Worker.
- Empty kubectl output normalizes to an absent object; malformed JSON fails.
- Foreign namespace/object/Secret ownership and invalid credential data fail.
- Incorrect cluster membership/readiness fails.
- The exact Helm list argv read from the playbook runs against a local HTTP
  Kubernetes API fixture with real Helm Secret-encoded releases. Deployed, failed
  and pending-upgrade states all remain visible; a different release is excluded
  by the name filter. The regression test reproduced `unknown flag: --all` before
  the fix and passed after removing that option from Helm list.
- Every Helm invocation in the playbook passes real Helm 4.3.3 argument parsing
  with `--help`, including rollback's valid `get values --all` invocation.
- Modified Helm archive or extracted binary fails checksum verification.
- The exact in-Pod Python probe ran against a real local Uvicorn/FastAPI process:
  HTTP health/readiness, unauthorized rejection, authenticated CRUD and metrics
  passed; the test task was removed and no credential appeared in probe output.
  The local test rewrote only the Service hostname to loopback. Actual Kubernetes
  Service DNS is verified later by executing that same probe inside the Pod.

Also parsed the complete Ansible YAML and checked the Bash wrapper with `bash -n`.
Ansible itself was not executed on Windows; `run-app.sh` runs its syntax check on
the student's actual AlmaLinux controller before opening an SSH connection.

Example local test command on a Linux development environment with PyYAML,
Jinja2 and the application's test dependencies installed:

```bash
python3 09_kubernetes/helm.py
HELM_TEST_BINARY="$PWD/09_kubernetes/.tools/helm/helm" \
  python3 -W error -m unittest discover -s 09_kubernetes/tests -v
```

These results validate local tooling, rendered configuration and probe behavior.
They are not evidence that a Helm release is deployed. Keep real Ansible recaps,
saved application evidence and history after install/upgrade/rollback on Arvan.

# Application validation - 0.8.0

## Student-observed prerequisite

The pinned official Python base image completed all four layers on AlmaLinux.
Docker reported the expected amd64 manifest digest and a successful download.

## Assistant-executed source/package checks

- 13 tests passed with Python warnings treated as errors on Windows/Python 3.13.
- Nine HTTP API tests: full task lifecycle, protected writes, no-key behavior,
  invalid/missing resources, bounded capacity, concurrent creation, metrics with
  bounded labels, secret exclusion and empty state in a fresh process.
- Two package/build checks verify complete dependency closure for Linux CPython
  3.12, exact wheel hashes, compatible versions, pinned/nonroot Docker stages and
  offline package installation.
- Two integration checks run a real local Uvicorn server over TCP and exercise
  the same standard-library client used by verify_local.py, including failure
  messages that omit credentials.
- All 22 bundled wheels independently matched official PyPI SHA256 metadata.
- 151 existing Ansible regression tests passed. Static parsing passed for 30
  Python files, 22 YAML files and five templates. The controller verifier also
  parses with Python 3.9 grammar.

## Pending live checks

A Docker daemon is not available in the assistant's Windows workspace. The
actual Docker build, Linux native wheel loading, memory/capability limits,
HEALTHCHECK and container cleanup must be verified on AlmaLinux using:

```bash
cd ~/devops-final-project/04_application
python3 verify_local.py
```

The Docker test target runs the nine API tests offline. The controller then
checks the final image over a random loopback port and writes non-secret evidence
only after successful checks and cleanup. Registry push, Kubernetes/Helm and
external HTTPS remain separate, unverified stages.

## Student-verified live Docker result (2026-12-17)

The student subsequently completed verify_local.py on AlmaLinux. Both image
builds succeeded, all nine in-container tests passed, final HTTP checks and
Docker HEALTHCHECK passed, and cleanup/evidence writing succeeded. The prior
pending-live section records the original 0.8.0 delivery state; those local Docker
checks are now complete. See docker-result-2026-12-17.md for the observed OCI
object IDs. Registry/CI and Kubernetes application deployment remain pending.

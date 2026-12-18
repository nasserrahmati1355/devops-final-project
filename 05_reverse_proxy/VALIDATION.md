# HTTPS-stage local validation - 0.11.0

Fourteen HTTPS tests passed with Python warnings treated as errors. Thirteen
existing Helm-stage tests also passed after protecting production from the
demonstration upgrade/rollback modes: 27 total.

Validation ran on Windows using official Helm 4.3.3 and Traefik 3.8.2 binaries.
The Traefik Windows archive matched GitHub's official release-asset SHA256
`a04b9fdfd658b4a1a748d1f90f5db8ef07ae54ecdf292fc2032a12803a9026b6`.
These validation binaries are not distributed in this small Linux overlay.

Tests covered rendered hostPort mappings, pinned image, Worker selector, one
replica/resource budget, nonroot/read-only configuration and default TLS store;
RBAC without cluster-wide Secret access; schema/scope rejection; foreign Helm
ownership/port claims and invalid app values; exact TLS Secret matching; and
refusal of foreign/incomplete certificate directories before cryptographic work.

Orchestration fixtures confirmed that check and repeated successful install do
not replay Helm changes; a partially completed successful install enables only
the missing application Ingress; and a failed release or foreign resource stops
before Helm mutation. These fixtures are not a real Kubernetes API conformance test.

The complete certificate-generation/check/reuse sequence also ran with real
OpenSSL. Both prod demonstration commands were executed and refused before any
connection or key-agent startup.

The integration test executed real Traefik and Uvicorn/FastAPI processes on
loopback. It used the chart's actual CLI arguments with test ports/paths, generated
a self-signed IP certificate with OpenSSL, and used the chart's TLS-store config
plus a test file-provider router. The exact public verification code passed
health/readiness/info/tasks/metrics, certificate fingerprint/IP checks and HTTP
redirect. A wrong IP and untrusted self-signed certificate both failed TLS
validation. The Kubernetes provider endpoint was directed to loopback; Kubernetes
RBAC, actual Ingress discovery, CNI host ports and cloud reachability still require
the student's real deployment. No real cluster or cloud mutation was run locally.

Python AST, full Ansible YAML/Jinja expressions and both Bash wrappers were parsed.
Ansible itself is not supported on this Windows validation host; the wrapper
checks syntax on AlmaLinux before connecting to nodes.

The provisioned Kubernetes lab now has an application to deploy: a FastAPI task API
with health/readiness endpoints, authenticated writes, bounded in-memory state and
Prometheus metrics. The image installs hash-locked bundled wheels offline, runs as
a nonroot user and includes a Docker health check.

Adds GitHub Actions tests on pull requests and default-branch pushes. A separate
job publishes a commit-specific GHCR image only after tests pass on main; PR jobs
have no package-write permission.

Validation: 13 local application/package/TCP tests and 151 infrastructure tests
passed. The student also built both Docker targets on AlmaLinux, passed all nine
API tests inside the restricted container, and verified real HTTP behavior and
Docker HEALTHCHECK. Kubernetes deployment and public HTTPS remain subsequent
milestones. Task data is intentionally ephemeral and supports one replica.

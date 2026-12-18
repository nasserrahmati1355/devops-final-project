# Image build and immutable deployment

The app source was created for this project; it is not a fork of an external
application. Dependencies, official base image and public wheel provenance are
locked in this directory. See README.md for the API contract and Docker limits.

From the project root on the controller, the verified local build is:

```bash
python3 04_application/verify_local.py
```

It builds the test target, runs the nine API tests with restricted networking,
builds the final target and verifies real HTTP/nonroot/Docker HEALTHCHECK behavior.
Base image acquisition is separate; subsequent pip installs use the bundled
hash-locked wheels offline. Successful actual evidence: docker-result-2026-12-17.md.

GitHub Actions uses `bash 10_cicd_gitops/ci.sh test`, then main-only `publish`.
Published tag format is `ghcr.io/nasserrahmati1355/rahmati-task-api:sha-<commit>`;
publication authenticates with the job's scoped GITHUB_TOKEN through stdin.
Do not run publish manually with a PAT. Actual deployed immutable reference:

```text
ghcr.io/nasserrahmati1355/rahmati-task-api@sha256:6540caf9ee9b678ff4adff0466b1dcfdbe0a2912a44206d038cb7ad76c46e6e5
```

This digest was published after the first merged PR, anonymously verified and
completely pulled on the controller and cluster. published-image-lock.json is
the machine-readable lock. New main builds can produce another digest because
revision labels change; they do not automatically change the running releases.

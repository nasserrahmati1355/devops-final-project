# Task API CI and image publication - 0.9.0

PR #1 merged and the main CI tests/publication passed in run 50032563449. Its
digest-pinned image is deployed on the actual cluster. Later source overlays,
including the 0.13.0 health tests added to ci.sh, still need a new branch, review
and successful GitHub run. Earlier green CI is not evidence for these newer files.

Pull requests into main and pushes to main run the same controller verifier that
the student successfully executed on AlmaLinux: build the test image offline,
run nine API tests in an isolated container, build the final image and verify
real HTTP, nonroot user and Docker HEALTHCHECK. Only the base image is pulled;
pip installs use the bundled checksum-locked wheelhouse. Manual dispatch runs
tests but does not publish.

A separate job needs successful tests and publishes only on a push to main in
nasserrahmati1355/devops-final-project. Test jobs have contents:read; only this
publication job has packages:write. Checkout is pinned to an official full commit
SHA and does not persist credentials. The workflow never uses pull_request_target.

The publication step uses the workflow's GITHUB_TOKEN through password-stdin.
No student PAT or cloud key is needed. It tags the image using the tested commit:

```text
ghcr.io/nasserrahmati1355/rahmati-task-api:sha-<40-character-commit>
```

The OCI source/revision labels connect the image to its repository. After push,
the script validates a matching RepoDigest and writes its exact digest reference
to the GitHub job summary. Later deployment must use the selected published
digest; a commit-specific tag alone is not proof of registry immutability.

GitHub initially publishes packages privately. Package visibility and anonymous
pull access must be checked after the first publication, independently of the
repository's visibility. See [GHCR authentication and visibility](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry).

Deployment flow: reviewed feature branch -> successful PR tests -> reviewed merge
into main -> successful main tests -> GHCR publication -> digest verification ->
Ansible/image staging -> Helm install/upgrade -> real HTTPS health check.
Image staging, Helm deployment and external HTTPS checks have now passed on the
real cluster. Deployment remains an explicit controller operation; no unattended
GitHub-to-cluster deployment or GitOps reconciler is claimed.

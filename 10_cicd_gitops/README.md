# Task API CI and image publication - 0.9.0

The workflow is prepared in .github/workflows/ci.yml. No actual GitHub run, PR
merge, GHCR publication or Kubernetes deployment has been observed yet.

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
The final three stages have not been implemented in this release.

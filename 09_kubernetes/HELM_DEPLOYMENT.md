# Internal application release - tooling 0.11.0

The 0.11.0 HTTPS stage reuses this chart and existing installations. Demonstration
upgrade/rollback modes now require dev to protect production ingress configuration.

Existing 0.10.0 users: extract `helm-application-fix-0.10.1.zip` over the project
before check/upgrade/rollback. The chart stays 0.10.0 and the image stays 0.8.0;
only the Helm list invocation and its tests/documentation change in this patch.

The public repository and PR #1 are real. Both main CI jobs passed and published
the image pinned in `../04_application/published-image-lock.json`. The controller
pulled it completely; the student also supplied a completed node/containerd pull.
The initial dev installation and runtime checks succeeded on the real cluster;
see [installation evidence](helm-install-dev-result-2026-12-17.md). Repeat check
and upgrade also passed; [actual upgrade evidence](helm-upgrade-dev-result-2026-12-17.md)
shows revision 2 deployed and original revision 1 superseded before rollback.
[Actual rollback](helm-rollback-dev-result-2026-12-17.md) to revision 1 configuration
then passed and restored the development message with all runtime checks passing.
[Prod installation](helm-install-prod-result-2026-12-17.md) also passed with its
production message and all runtime checks. Public HTTPS subsequently passed;
see [HTTPS evidence](../05_reverse_proxy/https-result-2026-12-17.md).

## Execute on AlmaLinux

For a first installation only, copy `helm-application-stage-0.10.0.zip` from the agreed Windows delivery directory
to `~/` on AlmaLinux, then extract it into the existing project. Leave the GitHub
shell open if desired: these commands use SSH, not GitHub authentication.

```bash
cd ~
unzip -o helm-application-stage-0.10.0.zip
cd ~/devops-final-project/06_ansible
bash run-app.sh install dev
```

The existing dev release has already been installed. Continue with the check and
upgrade/rollback commands below; do not repeat its install command.

The wrapper validates its arguments, prepares the locked binary without sudo,
checks Ansible syntax, starts its own temporary SSH agent and asks for the
existing key's passphrase. It kills only that agent when the run ends. No Arvan
key, registry password, new VM or additional paid cloud resource is required.
No system-wide Helm installation or copied kubeconfig is required.

Helm **v4.3.3** Linux amd64 is bundled. Its archive checksum matches the
[official release](https://github.com/helm/helm/releases/tag/v4.3.3); extracted
binary checksums are locked too. Helm 4.3 supports Kubernetes 1.34 through 1.37
according to the [version policy](https://helm.sh/docs/topics/version_skew/).
`helm.py` caches it in `09_kubernetes/.tools/helm/helm` on AlmaLinux. Ansible copies
the verified binary to `/opt/rahmati-devops/helm/v4.3.3/helm` on the Master.
Git excludes the binary cache/vendor archive; a source-only checkout downloads
the same official archive and requires the same locked checksum.

## Release behavior

- Release `rahmati-task-api`, namespace `rahmati-app-dev` or `rahmati-app-prod`.
- One replica, pinned to `rahmatik8sworker01`; `Recreate` strategy.
- Image pinned by the exact published digest, `IfNotPresent`; no latest tag.
- Internal ClusterIP Service on port 8080. No new public port is opened here.
- ConfigMap provides APP_ENV, APP_MESSAGE and APP_MAX_TASKS. Config changes
  update the pod-template checksum, so an upgrade restarts the process.
- Ansible creates an immutable, namespace-specific Kubernetes Secret containing
  a new random API write key. The chart references that existing Secret.
  Secret values are never passed as Helm values or command-line arguments,
  committed, printed or copied to local evidence. Existing owned keys are reused
  for upgrades/rollback. This Secret remains independent of Helm history.
- HTTP startup `/health`, readiness `/readyz`, liveness `/health` probes.
- Runtime UID/GID 10001, no service-account token mount, no privilege escalation,
  dropped capabilities, read-only root, RuntimeDefault seccomp and 16Mi memory
  `/tmp`. Dev requests 25m CPU/64Mi and limits 250m/128Mi; prod requests 50m/64Mi
  with the same limits. Running both environments consumes resources for both.
- Separate dev/prod values; values schema rejects extra settings, replicas other
  than one, malformed digests and invalid application settings.

Ingress defaults to disabled for a fresh internal release. The subsequent HTTPS
stage has enabled production ingress and verified the actual public endpoint;
see ../05_reverse_proxy/https-result-2026-12-17.md. Dev-only upgrade/rollback modes
preserve this production boundary. The walkthrough below records the earlier
internal exercise and is not an instruction to reset production values.

## Checks and upgrade/rollback exercise

Install must be used once per environment. An existing release causes a clear
refusal; `check` inspects it without issuing a Helm install/upgrade/rollback.
If install times out, inspect the failed release, Pods and events before choosing
an upgrade or rollback. There is no automatic uninstall, force replacement or
blind retry. Foreign namespace/resource/Secret ownership causes a refusal.

After successful install:

```bash
bash run-app.sh check dev
bash run-app.sh upgrade-demo dev
```

The first command should preserve the deployed revision. Verification creates,
updates and deletes its own temporary task. Evidence files are new on each check,
so the full play's changed count need not be zero. This is not an Ansible base-node
idempotence claim. An initial install normally records revision 1; the deliberate
message change records revision 2. Read the saved history before rollback and
select the actual original revision explicitly:

```bash
bash run-app.sh rollback dev 1
bash run-app.sh check dev
```

Rollback creates another Helm history revision referring to the selected previous
configuration. It verifies the selected revision's environment/image and then the
restored application message. It does not restore lost application data.
Initial prod installation uses `bash run-app.sh install prod`; its own namespace,
Secret and values keep its state independent. Prod is now installed and verified;
do not repeat install for an existing release.

Verification runs from the Master against Service `/health` and `/info`, and
executes the existing image's Python inside the application Pod to test Service
DNS, health/readiness, unauthenticated write rejection, authenticated create/read/
update/delete, metrics and cleanup. It checks the actual Worker, pinned image,
one ready replica and configured HTTP probes. No extra test image is downloaded.
Output and history are saved without credentials under
`06_ansible/artifacts/application/ENV-ACTION-TIMESTAMP.json` on AlmaLinux.

## Storage and recovery limits

Tasks intentionally live only in one process's memory. Pod restarts, upgrades and
rollbacks discard every task; do not store important data. One replica avoids
inconsistent independent in-memory stores. There is no database/PVC in this app,
so a database backup job would not preserve these tasks. Cluster Secret data is
base64 encoded, not encrypted by base64; keep administrative cluster access private.

This delivery changes source files but does not commit, push or merge them.
Create the next feature branch and review changes after the runtime tests pass.

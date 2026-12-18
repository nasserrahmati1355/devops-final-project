# Production HTTPS stage - 0.11.0

Prerequisite: existing 0.10.1 project with verified dev/prod installation and the
Traefik image already pulled on the Worker. The student supplied successful
Worker TCP80/443 listener and IngressClass checks (both empty), followed by the
complete pinned Traefik image pull. The public HTTPS deployment has now passed
all external checks; see [runtime evidence](https-result-2026-12-17.md).
This small overlay reuses the existing Helm binary, app image and cluster.

## Run on AlmaLinux

Transfer `https-ingress-stage-0.11.0.zip` from the agreed Windows project directory
to `~/` on the controller, then:

```bash
cd ~
unzip -o https-ingress-stage-0.11.0.zip
cd ~/devops-final-project/06_ansible
bash run-https.sh install
```

The wrapper checks syntax, creates its own temporary SSH agent, verifies the
existing key fingerprint and runs the play. It asks only for the SSH key's
passphrase. No cloud API key, registry login, additional VM, domain or paid cloud
load balancer is needed. It does not install packages or pull another image.

## What is deployed

- A small Helm chart creates one digest-pinned Traefik 3.8.2 Pod on the Worker,
  with `Recreate` strategy and host ports TCP80/443 mapped to unprivileged
  container ports 8000/8443. CNI portmap configuration and binary are preflighted.
- A dedicated `rahmati-traefik` IngressClass, not the cluster default.
- The controller watches only `rahmati-app-prod`. Cluster permissions allow
  read-only Node/IngressClass discovery. Namespaced permissions permit reading
  Services, EndpointSlices, Ingresses and Secrets in prod; the only write grant
  is updating the `task-api` and `grafana` Ingress statuses (the latter is added by
  monitoring stage 0.12.0). No CRDs or public Traefik dashboard are used.
- Traefik runs as UID/GID 65532 with dropped capabilities, read-only root,
  RuntimeDefault seccomp and 16Mi memory `/tmp`; requests 50m CPU/64Mi and limits
  500m/192Mi. It needs its narrowly scoped service-account token to watch routing.
- The existing prod application Helm release is upgraded with `--reuse-values`
  plus `task-api-public-values.yaml`, preserving its production configuration and
  existing API credential while enabling its Ingress. Dev remains internal.
- HTTP permanently redirects to HTTPS on public port 443, rather than container
  port 8443. Public TLS terminates at Traefik; the application Service uses HTTP.

The Master generates a 90-day self-signed RSA2048/SHA256 server certificate with
IP SAN `95.38.177.1` in the owned private directory `/etc/rahmati-devops/tls`.
The unencrypted private key is mode 0600 inside a mode-0700 directory; it is also
stored in the owned immutable Kubernetes TLS Secret for mounted use by Traefik.
It is never printed or fetched to the controller. Kubernetes Secret base64 is
encoding, not encryption; administrative cluster access controls protect it.
An existing owned matching pair is reused. Foreign/incomplete/mismatched files
or Secret data stop the workflow; an expiring certificate stops for explicit
renewal rather than silently replacing it.

The file provider configures this same certificate as the default TLS-store
certificate, so IP clients that send no matching DNS SNI still receive it.
The TLS minimum is 1.2. References:
[Ingress provider](https://doc.traefik.io/traefik/v3.8/reference/install-configuration/providers/kubernetes/kubernetes-ingress/),
[entrypoint redirection](https://doc.traefik.io/traefik/v3.8/reference/install-configuration/entrypoints/),
[default certificate](https://doc.traefik.io/traefik/v3.8/reference/routing-configuration/http/tls/tls-certificates/).

## Verification and evidence

The play reruns internal prod HTTP/DNS/authenticated CRUD checks, then fetches
only the public certificate to:

`06_ansible/artifacts/https/worker-95.38.177.1.crt`

From AlmaLinux, outside the cloud VMs, `verify_https.py` checks the certificate
chain, IP SAN and exact certificate fingerprint; HTTPS health/readiness/info/
tasks/metrics; expected production identity; and the HTTP-to-HTTPS redirect.
No certificate-validation bypass or API write key is used by this external test.
Routing propagation is retried at most six times; configuration changes are not
replayed by that retry loop. Successful public evidence and Helm histories are
saved under `06_ansible/artifacts/https/install-TIMESTAMP.json`.

After successful installation:

```bash
bash run-https.sh check

curl --cacert artifacts/https/worker-95.38.177.1.crt \
  https://95.38.177.1/health
```

You can also open `https://95.38.177.1/health` in a browser. A self-signed
certificate is not automatically trusted by browsers; the command above explicitly
trusts the exported public certificate and verifies the IP. This is the permitted
self-signed lab setup, not a publicly trusted CA certificate.

Repeat install skips already completed successful stages; check performs no Helm
install/upgrade/rollback. Both can create new local evidence and temporary CRUD
probe tasks that are removed. A failed/pending Helm release stops for inspection,
without force/uninstall or automatic retry. Failed runs report already submitted
operations; inspect them before choosing recovery. Owned installed resources can
remain even when a later external network test fails.

If the public check times out, preserve the error and inspect Worker firewall
TCP80/443 rules, cloud access, hostPort/CNI and the ingress Pod. There is no
automatic broadening of cloud rules. An Ingress that is ready internally does
not prove public access. Do not report HTTPS as complete until this test passes.

The application demonstration upgrade/rollback commands now require dev. This
prevents resetting prod's public Ingress values during a later demo. `run-app.sh
check prod` remains available; a future real prod upgrade should preserve and
review its ingress values. All app data remains ephemeral across restarts.

This overlay updates source files only; it does not commit or push them. Keep
generated keys, Secrets and runtime artifacts outside Git and the final ZIP.

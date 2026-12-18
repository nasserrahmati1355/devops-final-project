# Bash health automation - 0.13.0

Run on AlmaLinux after the verified 0.12.1 monitoring check:

```bash
cd ~
unzip -o bash-health-stage-0.13.0.zip
cd ~/devops-final-project/03_bash_automation
bash run-health.sh verify
```

Enter the existing SSH key passphrase locally. The wrapper owns a temporary
one-hour SSH agent, checks the fingerprint, saves a private log under
`artifacts/health-UTC-XXXXXX.log`, and removes its agent on exit. Existing agents
are unchanged. No new image, VM, cloud key or Grafana password is needed.

`verify` runs four cases: normal health, a nonexistent public path, a nonexistent
in-Pod path, then normal health again. The middle cases must print FAIL and
return exactly 1. These are deliberate HTTP404 requests; services are not stopped
or scaled. The wrapper succeeds only when all expected exit codes match, printing
`VERIFY: PASS`. Retain its real log as assignment evidence. Live execution of this
script has now passed; see [actual run evidence](health-result-2026-12-18.md).

## Checks

`health_check.sh` is the noninteractive Bash entry point. Its adjacent Python
standard-library helper handles JSON, Kubernetes checks and validated TLS:

- SSH to the known Master with the existing key and strict known-host checking.
  No agent forwarding or private-key copying occurs.
- Verify the Master marker, production Helm Deployment ownership, one ready Pod
  on Worker and the currently deployed immutable image digest.
- Execute a read-only loopback `/health` request inside that Pod. Require HTTP200
  and exactly `{"status":"ok","version":"0.8.0"}`.
- Independently request `https://95.38.177.1/health` from AlmaLinux. Validate the
  trusted project certificate, fingerprint, IP SAN, TLS and identical JSON.
  Redirects, HTTP200 with a bad body and certificate errors fail.

The default public certificate was already fetched by monitoring. If absent,
only the existing public certificate is fetched over trusted Master SSH. The
TLS private key and kubeconfig stay on Master. No API token is read or logged.
Both probes run even if the other fails, when their prerequisites are available.
The fixed identities, namespace, app version and image digest match this lab;
update the checker with a reviewed app deployment when those change.

## Ordinary and unattended use

```bash
bash run-health.sh check
```

For an already unlocked SSH agent in the current shell:

```bash
bash health_check.sh
printf 'Health exit=%s\n' "$?"
```

Core exit codes: **0** healthy, **1** a health/SSH/TLS failure, **2** invalid options
or missing prerequisites. Core SSH uses BatchMode and never prompts. The wrapper
preserves failure through `tee`. No timer/cron job is installed. Prerequisites:
Bash, Python3, OpenSSH client, the existing key, known Master host key and network
reachability. Advanced options are `--external-url HTTPS_URL`, `--internal-path
/PATH`, and `--ca-file PUBLIC_CERT`; see `--help`. Scratch files are private and
removed after a run; saved logs are excluded from Git and ZIPs.

## Validation and data scope

Ten local tests passed using native Bash, a real loopback HTTPS server and
temporary certificate, with SSH transport isolated by a fixture. They cover
success, HTTP404, wrong HTTP200 JSON, SSH failure, malformed internal output,
hostname mismatch, public certificate retrieval and foreign Deployment refusal.
These tests do not substitute for the student's live cluster run.

From the project root (Bash and OpenSSL required):

```bash
python3 -m unittest discover -s 03_bash_automation/tests -v
```

CI runs this suite before the Docker API tests. There is no database: task data
is intentionally in memory and lost on application Pod restart. The assignment's
conditional database backup script is therefore not applicable.

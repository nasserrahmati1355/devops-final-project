# Verified production HTTPS - 2026-12-17

Evidence source: student-provided output from `bash run-https.sh install` on
AlmaLinux. The external verification ran on the controller, outside the cloud VMs.

Public production URL: **https://95.38.177.1**.
Verified paths: `/health`, `/readyz`, `/info`, `/tasks`, `/metrics`.
Certificate trust, IP validation and the HTTP-to-HTTPS redirect all passed.
Public certificate SHA256:

`e99edd8e8232bb6fc580eda391534d4a504c694877bb009c7376db546877590d`

Reported verification time: `2026-12-17T17:42:57.420129+00:00`.

Worker preflight confirmed known identities, free host TCP80/443, the cached
Traefik digest and CNI portmap support. The guarded Master workflow completed,
fetched only the public certificate, passed external checks and saved evidence.

- Master recap: ok=10, changed=6, unreachable=0, failed=0, skipped=0.
- Worker recap: ok=8, changed=0, unreachable=0, failed=0, skipped=0.

Full generated internal/external evidence and Helm histories remain on AlmaLinux
under `06_ansible/artifacts/https/install-TIMESTAMP.json`. Only the final public
report and recaps were present in this excerpt; history revision numbers are not
inferred here. Selected fields are transcribed in the adjacent JSON file.

This is the assignment's self-signed IP-certificate setup. The external verifier
explicitly trusted the exported certificate and checked its IP and fingerprint;
it did not disable certificate verification. Browser/system trust stores do not
automatically trust this certificate. The public certificate is available on
AlmaLinux at `06_ansible/artifacts/https/worker-95.38.177.1.crt`.

Observability, two tested alerts, health automation and final Git/documentation/
video submission still require completion. No secret/key is recorded here.

# Monitoring image-download timeout - 2026-12-17

## Recovery verified

The student's subsequent canonical-digest pull with `--local` and
`--max-concurrent-downloads 1` completed and unpacked successfully. Cached content
was retained. The monitoring install then skipped both image downloads and passed
all installation/API/public checks; see [result](install-result-2026-12-17.md).
The initial timeout's root cause remains undetermined.

## Initial failure and chosen diagnostic

Evidence source: student-provided initial monitoring install output.
Prometheus image pull succeeded. The Grafana pull exited with timeout code 124
after 900 seconds, ending at 2026-12-17 18:54:40 on the guest. Its manifest was
received; the supplied progress excerpt still showed config/layers waiting.
The excerpt is incomplete, so no exact final byte count or root cause is inferred.

The failure occurred during Worker staging, before its promtool check and before
the Master monitoring installation play. No monitoring Helm installation or
Grafana credential creation was reached in this run. Preserve existing content;
do not delete containerd caches or restart the runtime as an automatic recovery.

A read-only mirror-manifest probe from the assistant's Windows environment failed
TLS handshake, so it does not establish Worker mirror reachability. Containerd
2.2.1's official CLI source confirms `images pull --local` and
`--max-concurrent-downloads 1`. A controlled, canonical-digest client-local pull
with live SSH progress was selected as the diagnostic/recovery step. Its
subsequent success is recorded above; no confirmed transfer-service bug or mirror
availability is claimed.

Source: [containerd v2.2.1 pull implementation](https://github.com/containerd/containerd/blob/v2.2.1/cmd/ctr/commands/images/pull.go).

After a successful pull under the original canonical reference, the existing
install wrapper can skip the cached image and proceed. Image version/digest,
cluster resource limits and daemon-wide registry settings stay as configured.

# Live health automation passed - 2026-12-18

Source: student terminal output from `bash run-health.sh verify`, after the
[private IPv4 recovery](../02_network_security/private-ip-recovery-2026-12-18.md).
This is a transcription of the supplied output, not the original runtime log.
Original controller log: `03_bash_automation/artifacts/health-20261218T072225Z-thqIbS.log`.

| Case | Reported UTC | Internal Pod | External HTTPS | Observed result |
| --- | --- | --- | --- | --- |
| Normal health | 2026-12-18T07:22:32Z | passed | passed | RESULT: PASS |
| Nonexistent public path | 2026-12-18T07:22:37Z | passed | HTTP404 | expected exit=1 |
| Nonexistent in-Pod path | 2026-12-18T07:22:40Z | failed request | passed | expected exit=1 |
| Normal health again | 2026-12-18T07:22:43Z | passed | passed | RESULT: PASS |

Final line: `VERIFY: PASS (healthy endpoints accepted; both HTTP failure cases returned exit=1)`.
The internal failure printed a clipped Python traceback; the original HTTP status
was not visible in that clipped excerpt. It occurred during the deliberately
nonexistent in-Pod path case. The wrapper verified exit1; it is not a real SSH
authentication failure. Normal checks verified ownership, readiness, pinned image,
loopback JSON and strict external certificate/IP/HTTP200/JSON validation.

No service stop, scale operation or deployment change was used by this verification.
The earlier failed invocation remains failed; this is a new successful run.

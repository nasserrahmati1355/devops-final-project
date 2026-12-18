# Recording and class presentation

The assignment requests a real 3-5 minute video and an approximately20-minute
class presentation. No video has been recorded or supplied yet. Add its actual
accessible link to video.md after recording; do not invent a URL or completion.

## Suggested 4-minute recording

| Time | Show | Explain |
| --- | --- | --- |
| 0:00-0:35 | Architecture diagram and two nodes | Arvan VMs, private network, kubeadm |
| 0:35-1:15 | Real kubectl node/Pod output and Helm histories | Ready nodes, dev/prod, actual upgrade/rollback |
| 1:15-1:55 | HTTPS /health and /info | certificate trust, prod version, pinned image |
| 1:55-2:45 | Logged-in Grafana dashboard | dev/prod targets, metrics, two tested alert rules |
| 2:45-3:25 | Saved real four-case health log | normal pass and deliberately nonzero failures |
| 3:25-4:00 | Repository PR and successful Actions run | reviewed source, tests, image publication |

Before recording, unlock the key and log into Grafana off camera. Do not show key
passphrases, device codes, terminal environment, Secret YAML, kubeconfig, private
TLS keys or password files. Infrastructure IPs and public certificate fingerprints
are already part of the project. Use the real saved alert events; label them as
recorded evidence rather than pretending alerts are currently firing.

For class, spend about3 minutes on architecture/budget,4 on Linux/network/Ansible
and the recovered incident,5 on app/Docker/Helm/HTTPS,4 on monitoring/health, and4
on Git/CI, limitations and questions. A live app/health demonstration matters more
than slides. Verify connectivity and certificate trust before class. Do not create
new production data or repeat destructive tests solely for the recording.

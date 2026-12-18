# Submission status - 2026-12-18

| Requirement | Evidence/status |
| --- | --- |
| Arvan VMs, inventory and private policy | 01_linux_infra/server_info.md; network/transport records |
| Ready kubeadm nodes and working cross-node network | 09_kubernetes/cluster_setup.md; network smoke; private-IP recovery |
| App, Dockerfile, >=2 API routes | 04_application/README.md, image_build.md, actual Docker result |
| Ansible >=2 roles and repeatability | node_base/container_runtime; base preparation and core preload changed=0 evidence |
| Dev/prod Helm, Secret/ConfigMap/probes | charts/task-api and actual install reports |
| Upgrade and rollback | actual dev result reports; fresh Helm histories collected on controller, contents awaiting review |
| External HTTPS /health | actual HTTPS report and live health result |
| Prometheus/Grafana and two tested alerts | 08_observability install, four events and separate successful health check |
| Bash health nonzero on error | 03_bash_automation/health-result-2026-12-18.md, four cases passed |
| Database backup | not applicable: no database; documented task data loss |
| Real branch/merged PR/green CI | PR1 and initial main run proved; later source overlays need a new reviewed PR/green run |
| Current server audit and kubectl output | both audits/tables passed; previous restart logs reviewed and retained, address-loss cause unknown |
| Architecture/deployment/lessons/deploy flow | source guides included; review against final state |
| 3-5 minute video | pending actual student recording/link in video.md |
| Final named ZIP + current repo link | final sanitized rahmati_final_project.zip pending audit/publication review |
| Grafana browser demonstration | API checks passed; actual visual recording still pending |

Historical failed commands retain their original status. Later recovery does not
retroactively make them green. Stage ZIPs are update overlays; they are not the
final named instructor submission. Do not mark pending rows complete without the
actual evidence. The approximately20-minute class presentation remains a live
student deliverable; demo_guide.md provides an outline.

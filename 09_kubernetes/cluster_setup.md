# kubeadm cluster and evidence index

The two Arvan Ubuntu nodes run kubeadm Kubernetes v1.37.4, containerd2.2.1 and
Flannel0.28.11 on private eth0. Both were Ready in the latest supplied output on
2026-12-18, with InternalIPs10.20.30.100 and10.20.30.234. The private-IP recovery
and complete API readiness pass are documented under 02_network_security.

The actual build used 06_ansible/bootstrap_cluster.yml after verified pinned
package/image/CNI staging. Read 06_ansible/KUBERNETES_SETUP.md and
06_ansible/CLUSTER_BOOTSTRAP.md for the ordered prerequisites. This is a kubeadm deployment on Arvan, not
a controller-local/minikube deployment. Master admin.conf stays on Master.

Evidence index:

- network-smoke-result-2026-12-17.md: cross-node overlay, DNS, Services,32KiB.
- helm-install-dev-result-2026-12-17.md: real dev installation and API checks.
- helm-upgrade-dev-result-2026-12-17.md: real dev message upgrade/revision2.
- helm-rollback-dev-result-2026-12-17.md: original revision1 configuration restored.
- helm-install-prod-result-2026-12-17.md: separate prod installation.
- kubectl_output/: actual current tables and Helm histories after run-audit.sh
  succeeds; do not call this directory populated before collecting it.
- ../05_reverse_proxy/https-result-2026-12-17.md: real external TLS checks.
- ../03_bash_automation/health-result-2026-12-18.md: actual Pod/external health
  checks and deliberate exit1 failure verification.

The current chart is 09_kubernetes/charts/task-api. Helm installs each environment
as rahmati-task-api in its own namespace. Existing credentials are independently
owned Secrets; the chart references them and never embeds credential values.
Follow HELM_DEPLOYMENT.md for exact release commands and limitations.

# Deployment and verification guide

This guide distinguishes the already running project from a fresh build. Read
the referenced module guides and evidence before running a mutating command.
Current live facts through 2026-12-18: both nodes Ready, dev/prod deployed,
production HTTPS and monitoring verified, both alerts fired/resolved, Bash
four-case verification passed. Both-node audit and later full monitoring recheck
also passed. Latest source PR/CI and actual recording remain pending. Private
address loss was recovered; its original cause remains unknown.

## Check the existing installation

On the AlmaLinux controller, from ~/devops-final-project:

```bash
cd 03_bash_automation
bash run-health.sh check
cd ../06_ansible
bash run-monitoring.sh check
bash run-audit.sh
```

Each wrapper asks for the existing key passphrase and owns its temporary agent.
Health check is read-only. Monitoring check refreshes its tools/evidence and
privately stores the existing Grafana password; it does not repeat alert injection.
The audit collects real node reports and current kubectl/Helm history tables.
No Arvan token is needed for these checks. Keep controller logs locally.

Public verification using the already fetched public certificate:

```bash
curl --cacert 06_ansible/artifacts/monitoring/worker-95.38.177.1.crt \
  --connect-timeout 5 --max-time 15 https://95.38.177.1/health
```

Expected JSON: {"status":"ok","version":"0.8.0"}. The certificate must be the
actual project certificate fetched by the monitoring/HTTPS workflow. It is a
self-signed lab certificate; browsers need explicit trust. Grafana URL:
https://95.38.177.1/grafana/, username admin. Password remains in
~/.config/rahmati-devops-final/monitoring/grafana-password, outside the repository.
Read it locally for login, never paste it into logs or recordings.

## Fresh rebuild sequence

Prerequisites: Ansible on the controller, locally supplied Arvan machine-user
token and permissions, passphrase-protected project key, provider-verified host
keys, sufficient quota/budget and authorized admin source addresses. Discovery
metadata and image/flavor availability must be refreshed; historical IDs/prices
are not a new purchase quote. Do not replay old uncertain POST recovery helpers.

1. Follow 06_ansible/PROVISIONING.md: discover live catalog, review network,
   firewall, key fingerprint, plan operations/cost and apply the current plan hash.
2. Verify root SSH, default/public routes, private TCP and UDP8472 in both
   directions. Update the inventory only for verified identities/addresses.
3. Follow 06_ansible/NODE_SETUP.md for fresh-node preparation (site.yml imports
   prepare_nodes.yml) with node_base and
   container_runtime roles. Repeat-run changed=0 evidence already exists for the
   original base setup. Fresh-node preflight intentionally refuses initialized
   clusters; do not rerun it just to obtain a new idempotence screenshot.
4. Follow 06_ansible/KUBERNETES_SETUP.md: pinned package/key verification, collect
   and verify digest-locked core images, preload and prepare CNI assets. Mirror
   transport still requires the canonical locked image digests; no TLS bypass.
5. Follow 09_kubernetes/cluster_setup.md for bootstrap and cross-node smoke checks.
6. Follow 09_kubernetes/HELM_DEPLOYMENT.md for dev/prod installs, protected CRUD,
   DNS/Service checks and dev-only upgrade/rollback. Read current history before
   selecting a rollback revision. The existing releases already have this evidence.
7. Follow 05_reverse_proxy/HTTPS_SETUP.md, then 08_observability/README.md. Alert
   injection mutates empty dev deliberately; it has already been demonstrated and
   need not be repeated for ordinary health checks.
8. Run 03_bash_automation/run-health.sh verify and 06_ansible/run-audit.sh.

Single replicas can cause brief interruption during upgrades; task data is
ephemeral. Existing Secret values, TLS keys and kubeconfig remain on their owning
systems. Never put them in Helm values, Git, screenshots or the submission ZIP.
See 10_cicd_gitops/deploy_flow.md for publication and deployment boundaries.

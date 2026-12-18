# Build, publication and explicit deployment flow

1. A feature branch opens a PR into main. Actions has read-only repository
   permission; checkout is pinned and does not persist credentials.
2. ci.sh test runs Bash syntax/health tests, then builds and verifies the offline
   Docker API targets. PR events cannot publish packages.
3. After review and successful checks, merge the exact reviewed head. A main push
   runs tests again. Only the expected repository/main push can enter publish.
4. The publication job has packages:write, uses GITHUB_TOKEN via password-stdin,
   builds a revision-labeled image, pushes a commit tag and records its digest.
5. The operator verifies the published digest/architecture and updates image
   locks/chart values in a separate reviewed deployment change if promotion is
   intended. A new published tag alone does not change the running app.
6. The AlmaLinux controller stages locked images, uses Ansible and the pinned
   Helm tool, and verifies Deployment/probes, Service/DNS, protected CRUD, metrics
   and external HTTPS. Dev upgrade/rollback exercises are scoped to dev.
7. Monitoring and Bash health checks confirm the resulting runtime. Failed
   deployment/checks require inspection; there is no blind force/uninstall loop.

Actual initial proof: PR1 merged, main run50032563449 succeeded and published the
digest in 04_application/published-image-lock.json. The image then passed real
dev/prod Helm deployment and HTTPS verification. Later source overlays still need
their own reviewed PR and green CI; earlier success is not proof for new files.

There is no automatic GitHub-to-cluster connection, stored cluster SSH credential
in Actions, Argo CD or background reconciler. The assignment allows a documented
deployment flow; this project uses explicit controller deployment. App state is
in-memory and updates may interrupt a single replica. History/rollback does not
restore tasks lost during a process restart.

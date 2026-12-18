# Helm list compatibility fix - 0.10.1

The first dev installation and its runtime checks succeeded. A later `check dev`
failed at `Read Helm releases in the existing namespace` with `unknown flag:
--all`. Its recap was ok=18, changed=0, failed=1, unreachable=0. Because the shell
used `set -e`, the subsequent upgrade and history-print commands did not execute.

Helm 4 list includes all release states by default. Removed only its obsolete
`--all` option, preserving the explicit namespace, exact release filter and JSON
output. The separate `helm get values --all` option is valid and retained.
Reference: [Helm list documentation](https://helm.sh/docs/helm/helm_list/).

Two additional tests exercise the real pinned Helm executable: a local Kubernetes
Secret-list fixture reproduces existing-release reads in deployed/failed/pending
states, and command parsing covers every Helm invocation in the playbook.
All thirteen stage tests passed. This does not claim that the corrected playbook
has already run on the student's cluster.

This is a small overlay for an existing 0.10.0 project, not a standalone bundle.
Copy the patch ZIP to `~/` on AlmaLinux, then:

```bash
cd ~
unzip -o helm-application-fix-0.10.1.zip
cd ~/devops-final-project/06_ansible
bash run-app.sh check dev
```

If check succeeds, continue with `bash run-app.sh upgrade-demo dev`, then read the
latest dev-upgrade-demo evidence history before selecting a rollback revision.
The chart version, remote application directory, image digest and existing Secret
are unchanged by this patch. Do not run install again for this existing release.

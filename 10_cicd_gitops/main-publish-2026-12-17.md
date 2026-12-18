# Successful main CI and registry publication - 2026-12-17

PR #1 was merged by the student using the verified feature-head constraint.
GitHub independently reported merged=true and merge commit:

136481a697527394bd5f969fdc5a47e37407bc24

Main workflow:
https://github.com/nasserrahmati1355/devops-final-project/actions/runs/50032563449

Observed status: completed, conclusion success. Both jobs succeeded:

- API and Docker tests: job 154233829468.
- Publish GHCR image: job 154234183419.

The actual publication log reported:

```text
ghcr.io/nasserrahmati1355/rahmati-task-api:sha-136481a697527394bd5f969fdc5a47e37407bc24
ghcr.io/nasserrahmati1355/rahmati-task-api@sha256:6540caf9ee9b678ff4adff0466b1dcfdbe0a2912a44206d038cb7ad76c46e6e5
```

The assistant then retrieved the registry manifest and config with anonymous
pull authorization, verified both SHA256 values and the config size, and checked
Linux amd64, runtime UID/GID 10001, application version 0.8.0, repository source
label and the exact merged revision label. No personal registry credential was
used. The immutable manifest bytes and selected metadata are recorded in
../04_application/published-image-manifest.json and published-image-lock.json.

The student then fast-forwarded the local main branch to the merge commit and
successfully pulled the complete published image on AlmaLinux using
`docker pull --platform linux/amd64` with the exact digest above. Docker reported
the same digest and completed all required layer downloads. Evidence source:
student-provided terminal output; no registry login was shown in that command.

This verifies real CI publication, anonymous metadata/config access and a full
controller image pull. Pulling from the Kubernetes nodes and application
deployment/Helm/HTTPS remain pending.

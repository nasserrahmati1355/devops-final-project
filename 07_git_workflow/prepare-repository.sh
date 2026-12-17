#!/usr/bin/env bash
# Create a real infrastructure baseline and a feature commit, locally only.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
if [[ -e .git || -n "$(git rev-parse --show-toplevel 2>/dev/null || true)" ]]; then
    printf '%s\n' 'A Git repository already exists here or in a parent directory. Inspect it before continuing; no reset or overwrite performed.' >&2
    exit 3
fi
for required_source in .gitignore VERSION 04_application/Dockerfile .github/workflows/ci.yml; do
    [[ -f "$required_source" ]] || { printf 'Missing project source: %s\n' "$required_source" >&2; exit 2; }
done
git init --initial-branch=main .
git config --local user.name 'naser rahmati'
git config --local user.email '46401681+nasserrahmati1355@users.noreply.github.com'
git config --local commit.gpgsign false
for baseline_path in .gitignore VERSION README.md 00_team 01_linux_infra 02_network_security 03_bash_automation 05_reverse_proxy 06_ansible 07_git_workflow 08_observability 09_kubernetes 11_documentation; do
    if [[ -e "$baseline_path" ]]; then git add -- "$baseline_path"; fi
done
git commit -m 'Record verified Ansible and Kubernetes infrastructure'
git switch -c feature/task-api
git add -- 04_application .github 10_cicd_gitops
git commit -m 'Add task API, verified Docker build and image CI'
git log --oneline --decorate --all -3
git diff --stat main...feature/task-api
git status --short
printf '%s\n' 'Local branches prepared. No repository, PR, image or message has been published.'

#!/usr/bin/env bash
# Install, inspect or exercise only the dedicated Helm application release.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
app_mode=${1:-check}
app_environment=${2:-dev}
app_revision=${3:-0}
case "$app_mode" in install|check|upgrade-demo|rollback) ;; *) echo 'Mode: install | check | upgrade-demo | rollback' >&2; exit 2 ;; esac
case "$app_environment" in dev|prod) ;; *) echo 'Environment: dev | prod' >&2; exit 2 ;; esac
if [[ "$app_environment" == prod && ( "$app_mode" == upgrade-demo || "$app_mode" == rollback ) ]]; then
    echo 'Use dev for the demonstration upgrade/rollback; production HTTPS is managed separately.' >&2; exit 2
fi
[[ "$app_revision" =~ ^[0-9]+$ ]] || { echo 'Revision must be a positive integer for rollback.' >&2; exit 2; }
if [[ "$app_mode" == rollback && "$app_revision" == 0 ]]; then
    echo 'Usage: bash run-app.sh rollback dev REVISION' >&2; exit 2
fi
for app_command in python3 ssh ssh-agent ssh-add ansible-playbook; do
    command -v "$app_command" >/dev/null
done
python3 ../09_kubernetes/helm.py >/dev/null
app_variables=( -e "app_mode=$app_mode" -e "app_environment=$app_environment" -e "app_rollback_revision=$app_revision" )
ansible-playbook -i inventory/hosts.yml deploy_app.yml "${app_variables[@]}" --syntax-check
eval "$(ssh-agent -s)" >/dev/null
cleanup_app_agent() {
    app_exit_status=$?
    trap - EXIT
    ssh-agent -k >/dev/null 2>&1 || true
    exit "$app_exit_status"
}
trap cleanup_app_agent EXIT
ssh-add -t 2h "$HOME/.ssh/devops-final-project"
ssh-add -l -E sha256 | grep -Fq 'SHA256:vqvUNU6TrtTuw3FeUaOlvm3R6dO+x8H/e3c49BMnVBY'
ansible-playbook -i inventory/hosts.yml deploy_app.yml "${app_variables[@]}"

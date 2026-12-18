#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
monitor_mode=${1:-check}
case "$monitor_mode" in install|check|test-alerts) ;; *) echo 'Usage: bash run-monitoring.sh install | check | test-alerts' >&2; exit 2 ;; esac
ansible-playbook -i inventory/hosts.yml deploy_monitoring.yml -e "monitor_mode=$monitor_mode" --syntax-check
eval "$(ssh-agent -s)" >/dev/null
cleanup_monitor_agent() {
    monitor_exit_status=$?
    trap - EXIT
    ssh-agent -k >/dev/null 2>&1 || true
    exit "$monitor_exit_status"
}
trap cleanup_monitor_agent EXIT
ssh-add -t 2h "$HOME/.ssh/devops-final-project"
ssh-add -l -E sha256 | grep -Fq 'SHA256:vqvUNU6TrtTuw3FeUaOlvm3R6dO+x8H/e3c49BMnVBY'
ansible-playbook -i inventory/hosts.yml deploy_monitoring.yml -e "monitor_mode=$monitor_mode"

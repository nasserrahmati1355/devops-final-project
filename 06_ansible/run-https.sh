#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
https_mode=${1:-check}
case "$https_mode" in install|check) ;; *) echo 'Usage: bash run-https.sh install | check' >&2; exit 2 ;; esac
ansible-playbook -i inventory/hosts.yml deploy_https.yml -e "https_mode=$https_mode" --syntax-check
eval "$(ssh-agent -s)" >/dev/null
cleanup_https_agent() {
    https_exit_status=$?
    trap - EXIT
    ssh-agent -k >/dev/null 2>&1 || true
    exit "$https_exit_status"
}
trap cleanup_https_agent EXIT
ssh-add -t 2h "$HOME/.ssh/devops-final-project"
ssh-add -l -E sha256 | grep -Fq 'SHA256:vqvUNU6TrtTuw3FeUaOlvm3R6dO+x8H/e3c49BMnVBY'
ansible-playbook -i inventory/hosts.yml deploy_https.yml -e "https_mode=$https_mode"

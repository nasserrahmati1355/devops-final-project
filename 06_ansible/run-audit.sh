#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
[[ $# == 0 ]] || { echo 'Usage: bash run-audit.sh' >&2; exit 2; }
ansible-playbook -i inventory/hosts.yml collect_audit.yml --syntax-check
eval "$(ssh-agent -s)" >/dev/null
cleanup_audit_agent() {
  audit_exit_status=$?
  trap - EXIT
  ssh-agent -k >/dev/null 2>&1 || true
  exit "$audit_exit_status"
}
trap cleanup_audit_agent EXIT
ssh-add -t 30m "$HOME/.ssh/devops-final-project"
ssh-add -l -E sha256 | grep -Fq 'SHA256:vqvUNU6TrtTuw3FeUaOlvm3R6dO+x8H/e3c49BMnVBY'
ansible-playbook -i inventory/hosts.yml collect_audit.yml

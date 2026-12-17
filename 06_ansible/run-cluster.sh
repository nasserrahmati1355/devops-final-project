#!/usr/bin/env bash
# Run the entire SSH workflow with one explicitly unlocked, session-scoped key.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
cluster_mode=${1:-check}
if [[ "$cluster_mode" != check && "$cluster_mode" != bootstrap && "$cluster_mode" != smoke ]]; then
    printf '%s\n' 'Usage: bash run-cluster.sh check | bootstrap | smoke' >&2
    exit 2
fi
for cluster_command in ssh ssh-agent ssh-add ansible ansible-playbook; do
    command -v "$cluster_command" >/dev/null || {
        printf 'Required command missing: %s\n' "$cluster_command" >&2
        exit 2
    }
done
cluster_playbook=''
case "$cluster_mode" in
    bootstrap) cluster_playbook=bootstrap_cluster.yml ;;
    smoke) cluster_playbook=smoke_network.yml ;;
esac
if [[ -n "$cluster_playbook" ]]; then
    ansible-playbook -i inventory/hosts.yml "$cluster_playbook" --syntax-check
fi
project_key="$HOME/.ssh/devops-final-project"
expected_fingerprint='SHA256:vqvUNU6TrtTuw3FeUaOlvm3R6dO+x8H/e3c49BMnVBY'
# This shell is a child process. The caller's agent environment is not changed.
cluster_agent_environment=$(ssh-agent -s)
eval "$cluster_agent_environment" >/dev/null
cleanup_cluster_agent() {
    cluster_exit_status=$?
    trap - EXIT
    ssh-agent -k >/dev/null 2>&1 || true
    exit "$cluster_exit_status"
}
trap cleanup_cluster_agent EXIT
printf '%s\n' 'Unlock the existing local project SSH key for this run.'
ssh-add -t 2h "$project_key"
loaded_key_details=$(ssh-add -l -E sha256)
project_key_verified=false
while read -r key_bits key_fingerprint key_description; do
    if [[ "$key_fingerprint" == "$expected_fingerprint" ]]; then
        project_key_verified=true
    fi
done <<< "$loaded_key_details"
if [[ "$project_key_verified" != true ]]; then
    printf '%s\n' 'The unlocked SSH key fingerprint differs from the project key; no connection attempted.' >&2
    exit 3
fi
ansible k8s -i inventory/hosts.yml -m ansible.builtin.ping -T 20
if [[ -n "$cluster_playbook" ]]; then
    ansible-playbook -i inventory/hosts.yml "$cluster_playbook"
fi

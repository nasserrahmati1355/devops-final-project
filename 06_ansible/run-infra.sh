#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
requested_mode=${1:-plan}
access_only=false
case "$requested_mode" in
    plan|apply) mode=$requested_mode ;;
    plan-access) mode=plan; access_only=true ;;
    apply-access) mode=apply; access_only=true ;;
    *) echo 'Usage: bash run-infra.sh plan | apply HASH | plan-access | apply-access HASH' >&2; exit 2 ;;
esac
approved_hash=${2:-}
if [[ "$mode" == apply && ! "$approved_hash" =~ ^[0-9a-f]{64}$ ]]; then
    echo 'Apply requires the SHA256 from a reviewed, current plan.' >&2
    exit 2
fi
ansible-playbook -i localhost, infrastructure.yml --syntax-check
trap 'unset ARVAN_API_KEY' EXIT
if [[ -z "${ARVAN_API_KEY:-}" ]]; then
    read -r -s -p 'Arvan API key: ' ARVAN_API_KEY
    printf '\n'
fi
export ARVAN_API_KEY
ansible-playbook -i localhost, infrastructure.yml \
    -e "infra_mode=$mode" -e "infra_access_only=$access_only" -e "approved_plan_sha256=$approved_hash"

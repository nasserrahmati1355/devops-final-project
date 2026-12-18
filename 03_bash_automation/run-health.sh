#!/usr/bin/env bash
# Interactive key unlock plus a private log; core health_check.sh stays batch-safe.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
health_mode=${1:-check}
if [[ $# -gt 0 ]]; then shift; fi
case "$health_mode" in check|verify) ;; *) echo 'Usage: bash run-health.sh check [OPTIONS] | verify' >&2; exit 2 ;; esac
if [[ "$health_mode" == verify && $# -ne 0 ]]; then echo 'verify takes no options' >&2; exit 2; fi
umask 077
mkdir -p artifacts
chmod 700 artifacts
health_log=$(mktemp artifacts/health-$(date -u +%Y%m%dT%H%M%SZ)-XXXXXX.log)
eval "$(ssh-agent -s)" >/dev/null
cleanup_health_agent() {
    health_exit_status=$?
    trap - EXIT
    ssh-agent -k >/dev/null 2>&1 || true
    exit "$health_exit_status"
}
trap cleanup_health_agent EXIT
ssh-add -t 1h "$HOME/.ssh/devops-final-project"
ssh-add -l -E sha256 | grep -Fq 'SHA256:vqvUNU6TrtTuw3FeUaOlvm3R6dO+x8H/e3c49BMnVBY'
echo "Health evidence: $PWD/$health_log"
verify_health() {
    echo 'CASE: normal health must succeed'
    bash health_check.sh || return 1
    echo 'CASE: nonexistent public path must fail'
    if bash health_check.sh --external-url https://95.38.177.1/rahmati-health-probe-not-found; then
        echo 'VERIFY FAILED: bad external endpoint was accepted'; return 1
    else
        health_negative_status=$?
        [[ "$health_negative_status" == 1 ]] || return 1
        echo "EXPECTED FAILURE confirmed: exit=$health_negative_status"
    fi
    echo 'CASE: nonexistent in-Pod path must fail'
    if bash health_check.sh --internal-path /rahmati-health-probe-not-found; then
        echo 'VERIFY FAILED: bad internal endpoint was accepted'; return 1
    else
        health_negative_status=$?
        [[ "$health_negative_status" == 1 ]] || return 1
        echo "EXPECTED FAILURE confirmed: exit=$health_negative_status"
    fi
    echo 'CASE: normal health must still succeed'
    bash health_check.sh || return 1
    echo 'VERIFY: PASS (healthy endpoints accepted; both HTTP failure cases returned exit=1)'
}
if [[ "$health_mode" == verify ]]; then
    verify_health 2>&1 | tee "$health_log"
else
    bash health_check.sh "$@" 2>&1 | tee "$health_log"
fi

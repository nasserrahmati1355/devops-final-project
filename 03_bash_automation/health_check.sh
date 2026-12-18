#!/usr/bin/env bash
# Noninteractive checker: 0=healthy, 1=probe failure, 2=usage/prerequisite failure.
set -uo pipefail
health_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
health_url='https://95.38.177.1/health'
health_internal_path='/health'
health_ca="$health_dir/../06_ansible/artifacts/monitoring/worker-95.38.177.1.crt"
while [[ $# -gt 0 ]]; do
    case "$1" in
        --external-url|--internal-path|--ca-file)
            [[ $# -ge 2 ]] || { echo 'Missing option value' >&2; exit 2; }
            case "$1" in
                --external-url) health_url=$2 ;;
                --internal-path) health_internal_path=$2 ;;
                --ca-file) health_ca=$2 ;;
            esac
            shift 2 ;;
        --help) echo 'Usage: bash health_check.sh [--external-url HTTPS_URL] [--internal-path /PATH] [--ca-file PUBLIC_CERT]'; exit 0 ;;
        *) echo 'Unknown health-check option' >&2; exit 2 ;;
    esac
done
[[ "$health_internal_path" =~ ^/[A-Za-z0-9/_-]*$ && ${#health_internal_path} -le 160 ]] || {
    echo 'Invalid internal health path' >&2; exit 2
}
for health_command in python3 ssh mktemp; do
    command -v "$health_command" >/dev/null || { echo "Missing command: $health_command" >&2; exit 2; }
done
python3 "$health_dir/health_probe.py" validate-url "$health_url" || exit 2
health_scratch=$(mktemp -d -t rahmati-health.XXXXXXXX) || exit 2
cleanup_health_scratch() {
    rm -f -- "$health_scratch/internal.json" "$health_scratch/internal.err" "$health_scratch/external.json" \
        "$health_scratch/external.err" "$health_scratch/server.crt" "$health_scratch/certificate.err"
    rmdir -- "$health_scratch" 2>/dev/null || true
}
trap cleanup_health_scratch EXIT
health_ssh=(-i "$HOME/.ssh/devops-final-project" -o IdentitiesOnly=yes -o StrictHostKeyChecking=yes
    -o ForwardAgent=no -o BatchMode=yes -o ConnectTimeout=10 -o ConnectionAttempts=1)
health_failures=0
printf 'HEALTH CHECK UTC=%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
if ssh "${health_ssh[@]}" root@95.38.186.205 "python3 - internal '$health_internal_path'" \
        < "$health_dir/health_probe.py" > "$health_scratch/internal.json" 2> "$health_scratch/internal.err" &&
        python3 "$health_dir/health_probe.py" validate-internal "$health_scratch/internal.json" 2>> "$health_scratch/internal.err"; then
    echo 'PASS internal prod Pod: ownership, readiness, pinned image and loopback health'
else
    echo 'FAIL internal prod Pod / SSH'
    head -c 600 "$health_scratch/internal.err" >&2
    printf '\n' >&2
    health_failures=1
fi
if [[ ! -r "$health_ca" ]]; then
    if ssh "${health_ssh[@]}" root@95.38.186.205 'cat /etc/rahmati-devops/tls/server.crt' \
            > "$health_scratch/server.crt" 2> "$health_scratch/certificate.err"; then
        health_ca="$health_scratch/server.crt"
    else
        echo 'FAIL obtaining the trusted public certificate over SSH'
        health_failures=1
    fi
fi
if [[ -r "$health_ca" ]] && python3 "$health_dir/health_probe.py" external "$health_url" "$health_ca" \
        > "$health_scratch/external.json" 2> "$health_scratch/external.err"; then
    echo 'PASS external HTTPS: trusted certificate, hostname/IP, HTTP200 and expected health JSON'
else
    echo 'FAIL external HTTPS'
    [[ ! -s "$health_scratch/external.err" ]] || head -c 600 "$health_scratch/external.err" >&2
    printf '\n' >&2
    health_failures=1
fi
if [[ "$health_failures" == 0 ]]; then
    echo 'RESULT: PASS'
    exit 0
fi
echo 'RESULT: FAIL'
exit 1

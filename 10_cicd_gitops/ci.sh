#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
ci_mode=${1:-}
if [[ "$ci_mode" != test && "$ci_mode" != publish ]]; then
    printf '%s\n' 'Usage: bash 10_cicd_gitops/ci.sh test | publish' >&2
    exit 2
fi
ci_base='docker.io/library/python@sha256:4a68d3169325c47e1bafbb86425220f03fbdff6f079a419e8d39407183288217'
if [[ "$ci_mode" == test ]]; then
    bash -n 03_bash_automation/health_check.sh
    bash -n 03_bash_automation/run-health.sh
    bash -n 01_linux_infra/server_audit.sh
    bash -n 06_ansible/run-audit.sh
    python3 -m unittest discover -s 03_bash_automation/tests -v
    python3 -m unittest discover -s 07_git_workflow/tests -p test_review_staged.py -v
    docker pull --platform linux/amd64 "$ci_base"
    python3 04_application/verify_local.py
    exit 0
fi
# Publishing is confined to the reviewed default-branch workflow and owner.
if [[ "${GITHUB_ACTIONS:-}" != true || "${GITHUB_EVENT_NAME:-}" != push ||
      "${GITHUB_REF:-}" != refs/heads/main ||
      "${GITHUB_REPOSITORY:-}" != nasserrahmati1355/devops-final-project ||
      ! "${GITHUB_SHA:-}" =~ ^[a-f0-9]{40}$ || -z "${GHCR_TOKEN:-}" ]]; then
    printf '%s\n' 'Publish requires the expected GitHub main-branch push workflow and token.' >&2
    exit 3
fi
ci_repository='ghcr.io/nasserrahmati1355/rahmati-task-api'
ci_image="$ci_repository:sha-$GITHUB_SHA"
docker pull --platform linux/amd64 "$ci_base"
docker build --pull=false --network=none --target final \
    --label "org.opencontainers.image.source=https://github.com/$GITHUB_REPOSITORY" \
    --label "org.opencontainers.image.revision=$GITHUB_SHA" \
    --tag "$ci_image" 04_application
printf '%s' "$GHCR_TOKEN" | docker login ghcr.io --username nasserrahmati1355 --password-stdin
ci_logout() {
    ci_exit_status=$?
    trap - EXIT
    docker logout ghcr.io >/dev/null 2>&1 || true
    exit "$ci_exit_status"
}
trap ci_logout EXIT
docker push "$ci_image"
ci_digest=$(docker image inspect "$ci_image" --format '{{json .RepoDigests}}' | python3 -c '
import json,re,sys
matches=[x for x in json.load(sys.stdin) if re.fullmatch(r"ghcr[.]io/nasserrahmati1355/rahmati-task-api@sha256:[a-f0-9]{64}",x)]
if len(matches)!=1: raise SystemExit("Expected one published GHCR digest")
print(matches[0])
')
printf 'Published image: %s\nDigest reference: %s\n' "$ci_image" "$ci_digest"
if [[ -n "${GITHUB_STEP_SUMMARY:-}" ]]; then
    printf '### Published application image\n\nTag: `%s`\n\nDigest: `%s`\n' "$ci_image" "$ci_digest" >> "$GITHUB_STEP_SUMMARY"
fi

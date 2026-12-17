# GitHub/CI stage validation - 0.9.0

Nine local tests passed. They cover isolated CLI/Git configuration with existing
credentials excluded, rejection of a wrong/reassigned account, verified CLI
archive extraction/cache repair, actual baseline/feature Git commits in a fresh
temporary repository, ignored credentials/state, refusal of an existing/parent
repository, read-only PR test jobs, full-SHA checkout pinning, main-owner-event-SHA
publish guards, password-stdin without token output, matching registry digest
reporting and logout with preserved failure status after a failed push.

Tests invoked only fake Docker/CLI responses and local temporary Git repositories;
no GitHub mutation or registry push was executed. Official CLI archive SHA256 and
its binary hash were verified. Current official checkout release metadata and
its Node 24 action definition were read and pinned to the full commit SHA.
Python files, workflow YAML and all new/workflow shell fragments parsed; the
controller helper parses under Python 3.9 grammar.

The student's actual Docker application tests are complete and recorded in
../04_application/docker-result-2026-12-17.md. Live GitHub CLI execution/login,
repository/PR creation, actual remote CI and GHCR publication remain pending.
Repository visibility has not been assumed while awaiting the student's choice.

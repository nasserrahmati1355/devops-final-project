# Publish the remaining source after local review

Repository is public under nasserrahmati1355. PR1 actually merged and its initial
main CI published the deployed image. Later ZIP overlays are not yet confirmed
committed or published. Do not reinitialize Git or rerun prepare-repository.sh.

First collect real audit evidence with `bash 06_ansible/run-audit.sh`. Review it
alongside the already passed health log. Then inspect local branch/state:

```bash
cd ~/devops-final-project
git status --short --branch
git diff --stat
git log -3 --oneline
```

The supplied state confirms dirty main tracking origin/main. Read-only GitHub
verification confirms main136481a697527394bd5f969fdc5a47e37407bc24. Both-node audit
and subsequent monitoring/HTTPS passed after private-address recovery. Apply
publication-review-0.14.1.zip before staging the updated evidence. From this state:

```bash
cd ~/devops-final-project
test "$(git branch --show-current)" = main
test "$(git rev-parse HEAD)" = 136481a697527394bd5f969fdc5a47e37407bc24
test "$(git remote get-url origin)" = https://github.com/nasserrahmati1355/devops-final-project.git
git switch -c feature/verified-operations
git add -- .gitignore VERSION README.md .github \
  00_team 01_linux_infra 02_network_security 03_bash_automation \
  04_application 05_reverse_proxy 06_ansible 07_git_workflow \
  08_observability 09_kubernetes 10_cicd_gitops 11_documentation
python3 07_git_workflow/review_staged.py
git diff --cached --stat
git status --short --branch
```

Use a set-e subshell so failed guards stop later commands. This creates a local
branch/index only, without commit/push/PR. Do not bypass a failed guard with
force/reset or skip findings. Review the staged file list before publication.

The next mutation depends on this actual state. From a normal dirty main checkout
at the previously merged commit, create a fresh `feature/verified-operations`
branch preserving local edits. If already on another branch, inspect before
choosing a base. Do not reset, force push, delete local history or silently include
unrelated work. The future commit should contain only project source, public
dependency bundles, reviewed non-secret reports and documentation.

For GitHub operations enter `python3 07_git_workflow/github.py shell`, which verifies
the intended account and isolates its Git/CLI config. Review the staged diff and
file list before committing; use final-pr-body.md for the PR description, updating
audit/test status to match actual outcomes. Check the PR's real CI, merge the
reviewed exact head, and then check the new main run/publication. Do not use the
old run's success as proof for the new files.

Exclude runtime artifacts, image/tool archives, private keys, .env, kubeconfig,
Grafana/API credentials and complete cloud API objects. Audit output is deliberately
small/public in scope but still requires human review. Public wheelhouse files
are build inputs with checksums, not secrets. Never add .tools or private config.

The new main publication can have a different revision-labeled image digest.
Do not automatically replace the already tested running image. Promoting a new
digest is a separate reviewed deployment change. The assignment's final source
ZIP will be assembled as rahmati_final_project/ after audit and publication review;
the stage ZIPs are update packages, not the final submission archive.

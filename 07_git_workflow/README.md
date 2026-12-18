# GitHub account and repository stage - 0.9.0

Current status: public repository nasserrahmati1355/devops-final-project exists,
PR1 merged, initial main CI and GHCR publication passed. Account ID46401681 was
verified. Later source overlays still require publication; follow FINAL_SOURCE_REVIEW.md.
The sections below describe the historical initial setup, not the current pending
action. Do not recreate the repository or rerun preparation over the existing Git tree.

Tooling0.14.1 adds the read-only indexed-source review documented in INDEX_REVIEW.md.
Use it after staging the remaining operations source; it never commits or pushes.

## First: authenticate the student's account

On AlmaLinux after extracting github-ci-stage-0.9.0.zip, run as naser:

```bash
cd ~/devops-final-project
python3 07_git_workflow/github.py login
```

The helper verifies/extracts the bundled official GitHub CLI 2.108.0 for Linux
amd64. SHA256 values and the official release URL are pinned in gh-cli-lock.json.
No system installation or sudo is needed. A source-only Git clone can download
that same checksum-verified release if the ignored vendor archive is absent.

Follow the CLI's device/browser login instructions using nasserrahmati1355.
Authorize the workflow scope in addition to the normal GitHub CLI repository
scopes. Enter one-time codes only on the GitHub page and do not copy credentials
into project files. On a headless machine, open the displayed URL on your usual
browser. Share the final Verified GitHub account line, not a token or device code.

The account check verifies both login and numeric ID and stops for another
account. Existing GH_TOKEN/GITHUB_TOKEN values are excluded from the child
process. CLI state is kept under ~/.config/rahmati-devops-final/gh, outside this
project. Git credential setup is confined to that directory's private gitconfig,
not the user's normal global Git configuration. GitHub CLI uses the available
credential store; its documented fallback is a private local plaintext file.
See [GitHub CLI login](https://cli.github.com/manual/gh_auth_login).

## Local branches after successful authentication

Enter a child shell carrying only the project GitHub/Git configuration:

```bash
python3 07_git_workflow/github.py shell
bash 07_git_workflow/prepare-repository.sh
```

The shell starts in the project directory. The preparation script refuses an
existing Git repository here or in a parent. On a fresh directory it creates:

1. main: verified infrastructure and documentation.
2. feature/task-api: actual application, offline Docker build and CI workflow.

Both commits use the student's name and GitHub noreply email. This does not push
anything. Generated artifacts, .env files, private-key files, image archives,
CLI caches and the bundled CLI archive are ignored. Review the displayed diff
and git status before publication. Do not rerun preparation over an existing repo;
share the output if a previous preparation stopped midway. No reset/force push
or remote deletion is part of this workflow. Exit returns to your normal shell.

## Repository and PR publication plan

After login, local review and the visibility choice, create the new repository
using one selected flag, --public or --private. An existing repository must be
reviewed before reuse; do not run repository creation against unrelated work.
The following subsequent operations will be performed in the project shell:

- Create the selected owner's devops-final-project repository.
- Add its HTTPS URL as origin and push main, then feature/task-api.
- Open a PR into main with pr-body.md using --body-file.
- Verify the actual API and Docker tests check is successful and review the PR.
- Merge the reviewed head; verify the new main CI run and GHCR publication.

These remote operations have not been executed. The configured workflow builds
PR code with read-only permissions and publishes only after successful tests on
main. CI/registry details are in ../10_cicd_gitops/README.md. Do not call a local
simulation or a prepared workflow a green GitHub run.

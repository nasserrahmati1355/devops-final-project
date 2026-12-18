# Student-observed GitHub authentication - 2026-12-17

The student completed github.py login on AlmaLinux. Browser auto-opening failed
because no browser launcher was installed, so the student completed the device
flow manually. GitHub CLI then reported successful authentication, HTTPS Git
protocol configuration and an expiring refreshable token.

Final verified identity:

```text
Verified GitHub account: nasserrahmati1355
```

The CLI reported plaintext credential storage. The helper's private GH_CONFIG_DIR
is outside the repository at
~/.config/rahmati-devops-final/gh; no token or credential file was supplied to the
assistant or included in this project. Normal global Git configuration is kept
separate by the helper's GIT_CONFIG_GLOBAL setting.

Repository visibility/creation, local feature-branch preparation, PR, remote
green CI and GHCR publication are not established by this authentication result.

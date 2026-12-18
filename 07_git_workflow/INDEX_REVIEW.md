# Local index review -0.14.1

Run `python3 07_git_workflow/review_staged.py` after staging intended source and
reviewed reports. It reads the complete Git index, including tracked files
unchanged by this commit. It does not read environment credentials or perform
commit, push, reset or network operations.

It refuses out-of-scope paths, tool/runtime caches, unexpected generated reports,
private/env/kubeconfig filenames, archives/binaries, symlinks/submodules and
unresolved conflicts. Locked application wheels and the six expected node/cluster/
history reports are allowed. Content checks catch private-key headers, GitHub
token formats, embedded kubeconfig client keys and long literal bearer credentials.
Findings print paths/reasons only, not values.

PASS is a focused pattern/path check, not proof every possible credential format
is absent. Review `git diff --cached`, the file list and actual audit reports.
Only reviewed project source belongs in this branch. Indexed blobs are checked:
cleaning a working file without restaging cannot hide an indexed credential.
Exit0 pass,1 findings,2 execution/repository error. No automatic unstage/delete.

Six unit/integration checks passed: public certificate/fingerprint handling,
private key/token rejection without value echo, generated paths/report scope,
symlink/unrelated scope, locked wheel/report acceptance and real index-vs-working
tree mismatch. CI runs these stdlib tests before the existing Docker tests.

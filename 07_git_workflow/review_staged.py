#!/usr/bin/env python3
"""Read-only, focused review of project paths and known credential patterns in the Git index."""
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys

ROOTS = {"00_team", "01_linux_infra", "02_network_security", "03_bash_automation",
         "04_application", "05_reverse_proxy", "06_ansible", "07_git_workflow",
         "08_observability", "09_kubernetes", "10_cicd_gitops", "11_documentation"}
ROOT_FILES = {"README.md", "VERSION", ".gitignore", ".github/workflows/ci.yml"}
FORBIDDEN_DIRS = {".git", ".tools", "artifacts", "__pycache__", ".pytest_cache", ".venv", "vendor"}
REPORTS = {
    "01_linux_infra/audit_output": {"rahmatik8smaster01.txt", "rahmatik8sworker01.txt"},
    "09_kubernetes/kubectl_output": {"nodes.txt", "pods.txt", "helm-history-dev.json", "helm-history-prod.json"},
}
PATTERNS = [
    ("private key header", re.compile(rb"(?m)^-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----\r?$")),
    ("GitHub credential pattern", re.compile(rb"(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{30,})")),
    ("embedded kubeconfig client key", re.compile(rb"(?m)^\s*client-key-data:\s*\S+")),
    ("literal bearer credential", re.compile(rb"Bearer [A-Za-z0-9_.-]{40,}")),
]


def problems(name, mode, content):
    path = PurePosixPath(name)
    issues = []
    if mode not in {"100644", "100755"}:
        issues.append("symlink, submodule or unsupported index mode")
    if name not in ROOT_FILES and (not path.parts or path.parts[0] not in ROOTS):
        issues.append("outside the project source scope")
    if any(part in FORBIDDEN_DIRS for part in path.parts):
        issues.append("generated/tool/private-state directory")
    if (path.name.startswith(".env") and path.name != ".env.example") or path.name.startswith("kubeconfig"):
        issues.append("environment or kubeconfig filename")
    if path.name in {"grafana-password", "id_rsa", "id_ed25519", "authorized_keys", "hosts.yml"} and name != "06_ansible/inventory/hosts.yml":
        issues.append("credential-state filename")
    if path.suffix.lower() in {".key", ".pem", ".zip", ".tar", ".gz", ".pyc", ".exe"}:
        issues.append("key, archive or generated binary extension")
    for directory, allowed in REPORTS.items():
        if name.startswith(directory + "/") and (path.parent.as_posix() != directory or path.name not in allowed):
            issues.append("unexpected generated report")
    if path.suffix == ".whl":
        if path.parent.as_posix() not in {"04_application/wheelhouse", "04_application/test-wheelhouse"}:
            issues.append("wheel outside the locked application wheelhouses")
    else:
        for description, pattern in PATTERNS:
            if pattern.search(content):
                issues.append(description)
    return issues


def git(root, *arguments):
    return subprocess.run(["git", "-C", str(root), *arguments], check=True, capture_output=True).stdout


def review(root):
    records = git(root, "ls-files", "--stage", "-z").split(b"\0")
    count = 0
    failures = []
    for record in records:
        if not record:
            continue
        metadata, raw_name = record.split(b"\t", 1)
        mode, oid, stage = metadata.decode("ascii").split()
        name = raw_name.decode("utf-8")
        if stage != "0":
            failures.append((name, ["unresolved index conflict"]))
            continue
        content = git(root, "cat-file", "blob", oid)
        issues = problems(name, mode, content)
        if issues:
            failures.append((name, issues))
        count += 1
    if not count:
        raise ValueError("Git index is empty")
    return count, failures


def main():
    root = Path(__file__).resolve().parents[1]
    top = Path(git(root, "rev-parse", "--show-toplevel").decode().strip()).resolve()
    if top != root:
        raise ValueError("Expected the independent project repository")
    count, failures = review(root)
    for name, issues in failures:
        print("BLOCKED: " + name + ": " + "; ".join(issues))
    if failures:
        return 1
    print("INDEX REVIEW: PASS (%s tracked/index files; known paths and credential patterns)" % count)
    print("Review the staged diff and audit reports; pattern checks are not a complete secrets guarantee.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, UnicodeError, OSError, subprocess.CalledProcessError) as error:
        print("Index review failed: " + str(error), file=sys.stderr)
        raise SystemExit(2)

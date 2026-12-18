#!/usr/bin/env python3
"""Prepare only the checksum-locked Helm binary; no sudo, kubeconfig or login."""
import hashlib
import json
import os
from pathlib import Path
import platform
import tarfile
import urllib.request

ROOT = Path(__file__).resolve().parent


def digest(data):
    return hashlib.sha256(data).hexdigest()


def verified_binary(archive, lock):
    if digest(archive.read_bytes()) != lock["archive_sha256"]:
        raise ValueError("Helm archive checksum mismatch")
    with tarfile.open(archive, "r:gz") as handle:
        member = handle.getmember(lock["member"])
        if not member.isfile() or member.size > 150_000_000:
            raise ValueError("Unexpected Helm archive member")
        binary = handle.extractfile(member).read()
    if digest(binary) != lock["binary_sha256"]:
        raise ValueError("Helm binary checksum mismatch")
    return binary


def prepare():
    if platform.system() != "Linux" or platform.machine() not in ("x86_64", "amd64"):
        raise ValueError("This bundle targets Linux amd64 only")
    lock = json.loads((ROOT / "helm-lock.json").read_text())
    cache = ROOT / ".tools" / "helm"
    cache.mkdir(parents=True, exist_ok=True, mode=0o700)
    target = cache / "helm"
    if target.exists():
        if digest(target.read_bytes()) != lock["binary_sha256"]:
            raise ValueError("Cached Helm checksum mismatch; inspect the cache")
        return target
    archive = ROOT / "vendor" / lock["archive"]
    if not archive.exists():
        # A source checkout excludes vendor. Its fallback is the same locked URL.
        archive = cache / lock["archive"]
        if not archive.exists():
            with urllib.request.urlopen(lock["url"], timeout=45) as response:
                content = response.read(40_000_001)
            if len(content) > 40_000_000 or digest(content) != lock["archive_sha256"]:
                raise ValueError("Downloaded Helm archive failed verification")
            archive.write_bytes(content)
    binary = verified_binary(archive, lock)
    temporary = target.with_suffix(".tmp")
    temporary.write_bytes(binary)
    temporary.chmod(0o700)
    os.replace(temporary, target)
    return target


if __name__ == "__main__":
    try:
        print(prepare())
    except (OSError, ValueError, KeyError, tarfile.TarError) as exc:
        raise SystemExit("Cannot prepare locked Helm: " + str(exc))

#!/usr/bin/env python3
"""Prepare or verify the two locked Flannel images without Docker or node changes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from collect_kubernetes_images import collect, sha256, validate_archive, platform_descriptor

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify-only', action='store_true')
    args = parser.parse_args()
    lock = json.loads((ROOT / 'files/flannel-lock.json').read_text())
    if hashlib.sha256((ROOT / 'files/kube-flannel.yml').read_bytes()).hexdigest() != lock['rendered_manifest_sha256']:
        raise ValueError('Vendored Flannel manifest checksum differs from the reviewed lock')
    rows = lock['images']
    if len(rows) != 2 or {r['name'] for r in rows} != {
        'ghcr.io/flannel-io/flannel:v0.28.11',
        'ghcr.io/flannel-io/flannel-cni-plugin:v1.10.0-flannel1'}:
        raise ValueError('Unexpected Flannel image set')
    for row in rows:
        proof = ROOT / 'files/image-platform-indexes' / (row['digest'].split(':')[1] + '.json')
        platform_descriptor(proof.read_bytes(), row['digest'])
    directory = ROOT / 'artifacts/cluster/images'
    if args.verify_only:
        manifest = json.loads((directory / 'manifest.json').read_text())
        if manifest.get('flannel_version') != lock['flannel_version'] or len(manifest['images']) != 2:
            raise ValueError('Unexpected Flannel bundle version or image count')
        for row in rows:
            matches = [r for r in manifest['images'] if r.get('name') == row['name']]
            if len(matches) != 1 or any(matches[0].get(k) != v for k, v in row.items()):
                raise ValueError('Flannel archive identity differs from official image lock')
            path = directory / row['archive']
            if sha256(path) != matches[0]['sha256']:
                raise ValueError('Flannel archive checksum mismatch')
            validate_archive(path, row['name'])
        print('Both Flannel archives and the pinned private-interface manifest verified.')
        return
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    records = [collect([], row, directory) for row in rows]
    temporary = directory / 'manifest.partial'
    temporary.write_text(json.dumps({'flannel_version': lock['flannel_version'], 'images': records}, indent=2) + '\n')
    os.replace(temporary, directory / 'manifest.json')
    print('Both Flannel images ready. Next syntax-check and run bootstrap_cluster.yml on AlmaLinux.')


if __name__ == '__main__':
    main()

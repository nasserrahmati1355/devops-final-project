#!/usr/bin/env python3
"""Collect/verify one officially locked BusyBox image for temporary network probes."""
import argparse
import json
import os
from pathlib import Path
from collect_kubernetes_images import collect, sha256, validate_archive, platform_descriptor

ROOT=Path(__file__).resolve().parent


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify-only',action='store_true')
    args=parser.parse_args()
    lock=json.loads((ROOT/'files/smoke-image-lock.json').read_text())
    if len(lock['images'])!=1 or lock['images'][0]['name']!='docker.io/library/busybox:1.37.0-glibc':
        raise ValueError('Unexpected network-probe image')
    row=lock['images'][0]
    proof=ROOT/'files/image-platform-indexes'/(row['digest'].split(':')[1]+'.json')
    platform_descriptor(proof.read_bytes(),row['digest'])
    directory=ROOT/'artifacts/smoke/images'
    if args.verify_only:
        manifest=json.loads((directory/'manifest.json').read_text())
        if len(manifest.get('images',[]))!=1:
            raise ValueError('Unexpected probe archive manifest')
        record=manifest['images'][0]
        if any(record.get(k)!=v for k,v in row.items()):
            raise ValueError('Probe archive identity differs from the official lock')
        path=directory/row['archive']
        if record.get('sha256')!=sha256(path): raise ValueError('Probe archive checksum mismatch')
        validate_archive(path,row['name'])
        print('Probe image archive verified. Run: bash run-cluster.sh smoke')
        return
    directory.mkdir(parents=True,exist_ok=True,mode=0o700)
    record=collect([],row,directory)
    temporary=directory/'manifest.partial'
    temporary.write_text(json.dumps({'images':[record]},indent=2)+'\n')
    os.replace(temporary,directory/'manifest.json')
    print('Probe image ready. Run verification, then bash run-cluster.sh smoke.')


if __name__=='__main__': main()

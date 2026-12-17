#!/usr/bin/env python3
"""Collect official-digest-pinned kubeadm images through a reachable mirror.

Runs on the Linux amd64 controller, never on Windows. No node changes, cloud API
calls, docker run, login or daemon reconfiguration. Requires Python 3.9+ and Docker.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import tarfile
import io
import urllib.request
import urllib.parse
import urllib.error

ROOT = Path(__file__).resolve().parent
VERSION = 'v1.37.4'
MIRROR = 'docker.m.daocloud.io/registry.k8s.io/'
COMPONENTS = {'kube-apiserver', 'kube-controller-manager', 'kube-scheduler',
              'kube-proxy', 'etcd', 'coredns/coredns', 'pause'}


def sha256(path):
    result = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            result.update(chunk)
    return result.hexdigest()


def validate_archive(path, image_name):
    """Check every Docker manifest dependency before accepting an export/cache.

    Read members in memory without extracting anything into the filesystem.
    SHA256 of the entire archive is checked separately across SSH transfer.
    """
    try:
        with tarfile.open(path) as archive:
            members = {m.name.removeprefix('./'): m for m in archive.getmembers()}

            def read(name):
                member = members.get(name)
                if member is None:
                    raise ValueError('Archive dependency missing: ' + name)
                stream = archive.extractfile(member)
                if stream is None:
                    raise ValueError('Archive dependency is not a readable file: ' + name)
                return stream

            with read('manifest.json') as stream:
                entries = json.load(stream)
            if not isinstance(entries, list) or len(entries) != 1:
                raise ValueError('Expected exactly one exported image')
            entry = entries[0]
            if image_name not in entry.get('RepoTags', []):
                raise ValueError('Archive does not name the intended Kubernetes image')
            with read(entry['Config']) as stream:
                config_bytes = stream.read()
            config = json.loads(config_bytes)
            if config.get('architecture') != 'amd64' or config.get('os') != 'linux':
                raise ValueError('Archive config is not Linux amd64')
            config_path = entry['Config']
            if config_path.startswith('blobs/sha256/'):
                if hashlib.sha256(config_bytes).hexdigest() != config_path.rsplit('/', 1)[1]:
                    raise ValueError('Archive config digest mismatch')
            layers = entry['Layers']
            if not isinstance(layers, list) or not layers:
                raise ValueError('Image archive has no layers')
            for layer in layers:
                with read(layer):
                    pass
    except (tarfile.TarError, OSError, KeyError, TypeError, json.JSONDecodeError) as error:
        raise ValueError('Unreadable or malformed image archive: ' + str(path)) from error


def resolve(requirements, lock):
    if requirements.get('kubernetes_version') != VERSION:
        raise ValueError('Image requirements have an unexpected Kubernetes version')
    rows = requirements.get('images')
    if not isinstance(rows, list) or len(rows) != 7 or len(set(rows)) != 7:
        raise ValueError('Expected seven distinct kubeadm image references')
    images = []
    components = set()
    for name in rows:
        match = re.fullmatch(r'registry\.k8s\.io/([a-z0-9/-]+):([A-Za-z0-9_.-]+)', name)
        if not match or match[1] not in COMPONENTS:
            raise ValueError('Unexpected kubeadm image reference')
        component, tag = match.groups()
        if component.startswith('kube-') and tag != VERSION:
            raise ValueError('Mixed Kubernetes image versions are forbidden')
        digest = lock['images'].get(name)
        if not isinstance(digest, str) or not re.fullmatch(r'sha256:[a-f0-9]{64}', digest):
            raise ValueError('Image/tag missing from the reviewed official promotion lock: ' + name)
        components.add(component)
        images.append({'name': name, 'digest': digest,
                       'mirror': MIRROR + component + '@' + digest,
                       'archive': component.replace('/', '-') + '-' + tag + '-amd64.tar'})
    if components != COMPONENTS:
        raise ValueError('Incomplete or duplicate kubeadm components')
    return images


def run(docker, *args, capture=False):
    result = subprocess.run(docker + list(args), check=True, timeout=600,
                            text=True, stdout=subprocess.PIPE if capture else None)
    return result.stdout if capture else None


def platform_descriptor(raw, expected_digest):
    if 'sha256:' + hashlib.sha256(raw).hexdigest() != expected_digest:
        raise ValueError('Platform index does not match the official promotion digest')
    doc = json.loads(raw)
    matches = [x for x in doc.get('manifests', [])
               if x.get('platform', {}).get('os') == 'linux'
               and x.get('platform', {}).get('architecture') == 'amd64']
    if len(matches) != 1:
        raise ValueError('Expected exactly one Linux amd64 platform in the official index')
    descriptor_path(matches[0])
    return matches[0]


def descriptor_path(descriptor):
    digest = descriptor.get('digest', '')
    if not re.fullmatch(r'sha256:[a-f0-9]{64}', digest):
        raise ValueError('Invalid registry content digest')
    if type(descriptor.get('size')) is not int or descriptor['size'] <= 0:
        raise ValueError('Invalid registry content size')
    return 'blobs/sha256/' + digest.split(':')[1]


class RegistryRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urllib.parse.urlsplit(newurl).scheme != 'https':
            raise ValueError('Refusing an insecure registry redirect')
        redirected = super().redirect_request(req, fp, code, msg, headers, newurl)
        if redirected and urllib.parse.urlsplit(newurl).netloc != urllib.parse.urlsplit(req.full_url).netloc:
            redirected.remove_header('Authorization')
        return redirected


class RegistryDownload:
    """Anonymous scoped bearer token; never persist/log tokens or invoke Docker."""
    def __init__(self, repository, directory):
        # Docker Hub uses a registry-specific hostname, so its repository must
        # not include docker.io again. Existing non-Hub routes remain intact.
        self.repository = repository.removeprefix('docker.io/')
        self.directory = directory
        self.opener = urllib.request.build_opener(RegistryRedirect())
        self._authorize()

    def _authorize(self):
        query = urllib.parse.urlencode({'service': 'docker.m.daocloud.io',
                                        'scope': 'repository:' + self.repository + ':pull'})
        with self.opener.open('https://docker.m.daocloud.io/auth/token?' + query, timeout=30) as response:
            auth = json.load(response)
        self.token = auth.get('token') or auth.get('access_token')
        if not isinstance(self.token, str) or not self.token:
            raise ValueError('Mirror did not return an anonymous registry token')

    def _open_content(self, url):
        for attempt in range(2):
            request = urllib.request.Request(url, headers={
                'Authorization': 'Bearer ' + self.token,
                'Accept': 'application/vnd.oci.image.manifest.v1+json, application/vnd.docker.distribution.manifest.v2+json'})
            try:
                return self.opener.open(request, timeout=60)
            except urllib.error.HTTPError as error:
                if error.code != 401 or attempt:
                    raise
                error.close()
                self._authorize()

    def download(self, descriptor, manifest=False):
        descriptor_path(descriptor)
        target = self.directory / descriptor['digest'].split(':')[1]
        if target.is_file() and target.stat().st_size == descriptor['size'] and 'sha256:' + sha256(target) == descriptor['digest']:
            return target
        kind = 'manifests' if manifest else 'blobs'
        url = 'https://docker.m.daocloud.io/v2/' + self.repository + '/' + kind + '/' + descriptor['digest']
        print('Downloading verified content:', descriptor['digest'], descriptor['size'], 'bytes', flush=True)
        partial = target.with_suffix('.partial')
        try:
            with self._open_content(url) as response, partial.open('wb') as stream:
                result = hashlib.sha256(); size = 0
                for chunk in iter(lambda: response.read(1024 * 1024), b''):
                    result.update(chunk); size += len(chunk); stream.write(chunk)
            if size != descriptor['size'] or 'sha256:' + result.hexdigest() != descriptor['digest']:
                raise ValueError('Registry blob failed digest/size verification')
            os.replace(partial, target)
        finally:
            if partial.exists(): partial.unlink()
        return target


def build_platform_archive(row, raw_index, output, cache, downloader_factory=RegistryDownload):
    """Assemble a complete single-platform OCI tar without the Docker image store."""
    selected = platform_descriptor(raw_index, row['digest'])
    cache.mkdir(parents=True, exist_ok=True, mode=0o700)
    repository = row['name'].rsplit(':', 1)[0]
    client = downloader_factory(repository, cache)
    manifest_path = client.download(selected, manifest=True)
    manifest = json.loads(manifest_path.read_bytes())
    descriptors = [manifest['config']] + manifest['layers']
    files = {descriptor_path(selected): manifest_path}
    for descriptor in descriptors:
        files[descriptor_path(descriptor)] = client.download(descriptor)
    selected = dict(selected, annotations={
        'io.containerd.image.name': row['name'],
        'org.opencontainers.image.ref.name': row['name']})
    metadata = {
        'oci-layout': {'imageLayoutVersion': '1.0.0'},
        'index.json': {'schemaVersion': 2, 'mediaType': 'application/vnd.oci.image.index.v1+json', 'manifests': [selected]},
        'manifest.json': [{'Config': descriptor_path(manifest['config']), 'RepoTags': [row['name']],
                           'Layers': [descriptor_path(x) for x in manifest['layers']]}]}
    with tarfile.open(output, 'w') as archive:
        for name, value in metadata.items():
            data = json.dumps(value).encode()
            member = tarfile.TarInfo(name); member.size = len(data)
            archive.addfile(member, io.BytesIO(data))
        for name, path in files.items(): archive.add(path, arcname=name, recursive=False)


def collect(docker, row, directory):
    target = directory / row['archive']
    receipt = target.with_suffix('.json')
    if target.is_file() and receipt.is_file():
        old = json.loads(receipt.read_text())
        if all(old.get(k) == row[k] for k in row) and old.get('sha256') == sha256(target):
            try:
                validate_archive(target, row['name'])
            except ValueError as error:
                print('Incomplete cached archive; rebuilding:', row['name'], str(error), flush=True)
            else:
                print('Verified archive already cached:', row['name'], flush=True)
                return old
    partial = target.with_suffix('.partial')
    try:
        index_file = ROOT / 'files/image-platform-indexes' / (row['digest'].split(':')[1] + '.json')
        if index_file.is_file():
            print('Building a verified single-platform OCI archive directly:', row['name'], flush=True)
            build_platform_archive(row, index_file.read_bytes(), partial, directory / '_registry-blobs')
        else:
            run(docker, 'pull', '--platform', 'linux/amd64', row['mirror'])
            details = json.loads(run(docker, 'image', 'inspect', row['mirror'], capture=True))
            if len(details) != 1 or details[0].get('Architecture') != 'amd64' or details[0].get('Os') != 'linux':
                raise ValueError('Mirror image platform differs from Linux amd64')
            if row['mirror'] not in details[0].get('RepoDigests', []):
                raise ValueError('Docker did not confirm the official requested digest')
            run(docker, 'tag', row['mirror'], row['name'])
            with partial.open('wb') as stream:
                subprocess.run(docker + ['save', '--platform', 'linux/amd64', row['name']],
                               stdout=stream, check=True, timeout=600)
        validate_archive(partial, row['name'])
        os.replace(partial, target)
    finally:
        if partial.exists():
            partial.unlink()
    record = dict(row, sha256=sha256(target))
    receipt.write_text(json.dumps(record, indent=2) + '\n')
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sudo-docker', action='store_true', help='Use sudo docker without changing socket permissions')
    parser.add_argument('--verify-only', action='store_true', help='Verify every manifest/archive without Docker or network access')
    args = parser.parse_args()
    if platform.system() != 'Linux' or platform.machine() not in ('x86_64', 'amd64'):
        raise SystemExit('Run this on the Linux amd64 AlmaLinux controller')
    requirements = json.loads((ROOT / 'artifacts/kubernetes/required-images.json').read_text())
    lock = json.loads((ROOT / 'files/kubernetes-image-lock.json').read_text())
    rows = resolve(requirements, lock)
    directory = ROOT / 'artifacts/kubernetes/images'
    if args.verify_only:
        manifest = json.loads((directory / 'manifest.json').read_text())
        records = manifest.get('images', [])
        if manifest.get('kubernetes_version') != VERSION or manifest.get('official_commit') != lock['official_commit']:
            raise SystemExit('Manifest does not match the reviewed release/provenance')
        if len(records) != len(rows) or {x.get('name') for x in records} != {x['name'] for x in rows}:
            raise SystemExit('Incomplete image manifest')
        for row in rows:
            record = next(x for x in records if x['name'] == row['name'])
            if any(record.get(k) != row[k] for k in row):
                raise SystemExit('Manifest image identity differs from official lock')
            path = directory / row['archive']
            if record.get('sha256') != sha256(path):
                raise SystemExit('Archive checksum mismatch: ' + row['archive'])
            validate_archive(path, row['name'])
        print('All seven archive checksums, config/platform and layer dependencies verified.')
        return
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    docker = ['sudo', 'docker'] if args.sudo_docker else ['docker']
    records = [collect(docker, row, directory) for row in rows]
    manifest = {'kubernetes_version': VERSION, 'official_commit': lock['official_commit'], 'images': records}
    temporary = directory / 'manifest.partial'
    temporary.write_text(json.dumps(manifest, indent=2) + '\n')
    os.replace(temporary, directory / 'manifest.json')
    print('All seven archives verified. Next run preload_kubernetes_images.yml. No cluster has been initialized.')


if __name__ == '__main__':
    main()

"""Image source, platform, corruption and interrupted-export checks without Docker/network."""
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import io
import hashlib
import tarfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('collection', ROOT / 'collect_kubernetes_images.py')
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


def archive_fixture(path, name, missing=None, architecture='amd64'):
    config = json.dumps({'architecture': architecture, 'os': 'linux'}).encode()
    config_path = 'blobs/sha256/' + hashlib.sha256(config).hexdigest()
    layer = b'layer bytes'
    layer_path = 'blobs/sha256/' + hashlib.sha256(layer).hexdigest()
    entries = {'manifest.json': json.dumps([{'RepoTags': [name], 'Config': config_path,
                                           'Layers': [layer_path]}]).encode(),
               config_path: config, layer_path: layer}
    if missing == 'config': entries.pop(config_path)
    if missing == 'layer': entries.pop(layer_path)
    with tarfile.open(path, 'w') as archive:
        for key, data in entries.items():
            member = tarfile.TarInfo(key); member.size = len(data)
            archive.addfile(member, io.BytesIO(data))


class CollectionTests(unittest.TestCase):
    def setUp(self):
        self.lock = json.loads((ROOT / 'files/kubernetes-image-lock.json').read_text())
        self.names = ['registry.k8s.io/' + name + ':v1.37.4' for name in
                      ('kube-apiserver', 'kube-controller-manager', 'kube-scheduler', 'kube-proxy')]
        for component in ('etcd', 'coredns/coredns', 'pause'):
            self.names.append(next(name for name in self.lock['images']
                                   if name.startswith('registry.k8s.io/' + component + ':')))
        self.requirements = {'kubernetes_version': 'v1.37.4', 'images': self.names}
        self.rows = module.resolve(self.requirements, self.lock)

    def test_all_components_pinned_to_official_digests_and_canonical_tags(self):
        self.assertEqual(len(self.rows), 7)
        for row in self.rows:
            self.assertEqual(row['digest'], self.lock['images'][row['name']])
            self.assertTrue(row['mirror'].endswith('@' + row['digest']))
            self.assertNotIn('/', row['archive'])

    def test_known_pause_digest_matches_official_release(self):
        self.assertEqual(self.lock['images']['registry.k8s.io/pause:3.10'],
                         'sha256:ee6521f290b2168b6e0935a181d4cff9be1ac3f505666ef0e3c98fae8199917a')

    def test_reject_unreviewed_mixed_or_incomplete_requirements(self):
        bad_lists = [self.names[:-1], self.names[:-1] + [self.names[0]],
                     ['evil.example/a:latest'] + self.names[1:],
                     [self.names[0].replace('v1.37.4', 'v1.36.0')] + self.names[1:]]
        for images in bad_lists:
            with self.subTest(images=images), self.assertRaises(ValueError):
                module.resolve(dict(self.requirements, images=images), self.lock)
        with self.assertRaises(ValueError):
            module.resolve(self.requirements, {'images': {}})

    def test_platform_or_digest_mismatch_prevents_tag_and_export(self):
        row = self.rows[0]
        for details in ({'Architecture': 'arm64', 'Os': 'linux', 'RepoDigests': [row['mirror']]},
                        {'Architecture': 'amd64', 'Os': 'linux', 'RepoDigests': ['other@sha256:bad']}):
            with tempfile.TemporaryDirectory() as directory, patch.object(module, 'run') as run:
                run.side_effect = [None, json.dumps([details])]
                with self.assertRaises(ValueError):
                    module.collect(['docker'], row, Path(directory))
                self.assertEqual(run.call_count, 2)
                self.assertEqual(list(Path(directory).iterdir()), [])

    def test_valid_cached_archive_does_not_pull_again(self):
        row = self.rows[0]
        with tempfile.TemporaryDirectory() as directory, patch.object(module, 'run') as run:
            target = Path(directory) / row['archive']
            archive_fixture(target, row['name'])
            receipt = dict(row, sha256=module.sha256(target))
            target.with_suffix('.json').write_text(json.dumps(receipt))
            self.assertEqual(module.collect(['docker'], row, Path(directory)), receipt)
            run.assert_not_called()

    def test_corrupt_cache_is_not_trusted(self):
        row = self.rows[0]
        with tempfile.TemporaryDirectory() as directory, patch.object(module, 'run') as run:
            target = Path(directory) / row['archive']
            target.write_bytes(b'corrupt')
            target.with_suffix('.json').write_text(json.dumps(dict(row, sha256='0' * 64)))
            run.side_effect = subprocess.CalledProcessError(1, ['docker', 'pull'])
            with self.assertRaises(subprocess.CalledProcessError):
                module.collect(['docker'], row, Path(directory))
            self.assertEqual(run.call_args.args[1], 'pull')

    def test_failed_save_preserves_previous_archive_and_cleans_partial(self):
        row = self.rows[0]
        details = {'Architecture': 'amd64', 'Os': 'linux', 'RepoDigests': [row['mirror']]}
        with tempfile.TemporaryDirectory() as directory, patch.object(module, 'run') as run:
            target = Path(directory) / row['archive']
            target.write_bytes(b'old archive')
            run.side_effect = [None, json.dumps([details]), None]
            with patch.object(module.subprocess, 'run', side_effect=subprocess.CalledProcessError(1, ['docker', 'save'])):
                with self.assertRaises(subprocess.CalledProcessError):
                    module.collect(['docker'], row, Path(directory))
            self.assertEqual(target.read_bytes(), b'old archive')
            self.assertFalse(target.with_suffix('.partial').exists())

    def test_missing_config_layers_wrong_platform_or_tag_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'image.tar'
            for missing, architecture in [('config', 'amd64'), ('layer', 'amd64'), (None, 'arm64')]:
                archive_fixture(path, self.rows[0]['name'], missing, architecture)
                with self.assertRaises(ValueError):
                    module.validate_archive(path, self.rows[0]['name'])
            archive_fixture(path, self.rows[0]['name'])
            with self.assertRaises(ValueError): module.validate_archive(path, 'registry.k8s.io/other:v1')
            module.validate_archive(path, self.rows[0]['name'])

    def test_matching_archive_checksum_does_not_hide_missing_config(self):
        row = self.rows[0]
        with tempfile.TemporaryDirectory() as directory, patch.object(module, 'run') as run:
            target = Path(directory) / row['archive']
            archive_fixture(target, row['name'], missing='config')
            target.with_suffix('.json').write_text(json.dumps(dict(row, sha256=module.sha256(target))))
            run.side_effect = subprocess.CalledProcessError(1, ['docker', 'pull'])
            with self.assertRaises(subprocess.CalledProcessError): module.collect(['docker'], row, Path(directory))
            run.assert_called_once()

    def test_export_is_platform_specific_and_invalid_export_never_replaces_cache(self):
        row = self.rows[0]
        details = {'Architecture': 'amd64', 'Os': 'linux', 'RepoDigests': [row['mirror']]}
        with tempfile.TemporaryDirectory() as directory, patch.object(module, 'run') as run:
            target = Path(directory) / row['archive']; target.write_bytes(b'previous archive')
            run.side_effect = [None, json.dumps([details]), None]
            def export(argv, stdout, **kwargs):
                self.assertEqual(argv, ['docker', 'save', '--platform', 'linux/amd64', row['name']])
                stdout.write(b'invalid docker export')
            with patch.object(module.subprocess, 'run', side_effect=export):
                with self.assertRaises(ValueError): module.collect(['docker'], row, Path(directory))
            self.assertEqual(target.read_bytes(), b'previous archive')
            self.assertFalse(target.with_suffix('.partial').exists())

    def test_platform_index_is_authenticated_by_official_parent_digest(self):
        path = ROOT / 'files/image-platform-indexes/6ecefbe2510c4a30573a62a4d6dd175acf881ca67003fcd91849a16df7a724d5.json'
        raw = path.read_bytes()
        descriptor = module.platform_descriptor(raw, 'sha256:' + path.stem)
        self.assertEqual(descriptor['digest'], 'sha256:1f445fa5dd06b08f3c0cf9f46e2891e9bc66cbf7e0b9c66627c40658edf4bc98')
        with self.assertRaises(ValueError): module.platform_descriptor(raw + b' ', 'sha256:' + path.stem)
        for entries in ([], [descriptor, descriptor], [dict(descriptor, platform={'os':'linux','architecture':'arm64'})]):
            data = json.dumps({'manifests': entries}).encode()
            with self.assertRaises(ValueError): module.platform_descriptor(data, 'sha256:' + hashlib.sha256(data).hexdigest())

    def test_direct_oci_archive_has_complete_canonical_content(self):
        payloads = {}
        def blob(data, media_type):
            digest = 'sha256:' + hashlib.sha256(data).hexdigest(); payloads[digest] = data
            return {'digest':digest, 'size':len(data), 'mediaType':media_type}
        config = blob(json.dumps({'os':'linux','architecture':'amd64'}).encode(), 'application/vnd.oci.image.config.v1+json')
        layer = blob(b'example compressed-layer content', 'application/vnd.oci.image.layer.v1.tar+gzip')
        manifest = blob(json.dumps({'schemaVersion':2,'config':config,'layers':[layer]}).encode(), 'application/vnd.oci.image.manifest.v1+json')
        manifest['platform'] = {'os':'linux','architecture':'amd64'}
        index = json.dumps({'schemaVersion':2,'manifests':[manifest]}).encode()
        row = dict(self.rows[0], digest='sha256:' + hashlib.sha256(index).hexdigest())
        class FakeDownload:
            def __init__(self, repository, directory):
                if repository != row['name'].rsplit(':', 1)[0]: raise AssertionError('Incorrect upstream registry namespace')
                self.directory = directory
            def download(self, descriptor, manifest=False):
                path = self.directory / descriptor['digest'].split(':')[1]
                path.write_bytes(payloads[descriptor['digest']]); return path
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / 'image.tar'
            module.build_platform_archive(row, index, archive, Path(directory)/'cache', FakeDownload)
            module.validate_archive(archive, row['name'])
            with tarfile.open(archive) as tar:
                exported = json.load(tar.extractfile('index.json'))
                self.assertEqual(exported['manifests'][0]['digest'], manifest['digest'])
                self.assertEqual(exported['manifests'][0]['annotations']['io.containerd.image.name'], row['name'])
            row = dict(row, name='ghcr.io/flannel-io/flannel:v0.28.11')
            module.build_platform_archive(row, index, archive, Path(directory)/'cache', FakeDownload)
            module.validate_archive(archive, row['name'])

    def test_direct_download_rejects_bad_bytes_and_reuses_only_verified_blobs(self):
        descriptor = {'digest':'sha256:' + hashlib.sha256(b'correct').hexdigest(), 'size':7}
        client = object.__new__(module.RegistryDownload)
        client.repository = 'registry.k8s.io/etcd'; client.token = 'test-not-a-real-token'
        with tempfile.TemporaryDirectory() as directory:
            client.directory = Path(directory)
            from unittest.mock import Mock
            client.opener = Mock()
            client.opener.open.return_value = io.BytesIO(b'incorrect')
            with self.assertRaises(ValueError): client.download(descriptor)
            self.assertEqual(list(client.directory.iterdir()), [])
            path = client.directory / descriptor['digest'].split(':')[1]; path.write_bytes(b'correct')
            client.opener.reset_mock()
            self.assertEqual(client.download(descriptor), path)
            client.opener.open.assert_not_called()

    def test_registry_redirect_does_not_leak_bearer_token_to_other_hosts(self):
        request = module.urllib.request.Request('https://docker.m.daocloud.io/blob', headers={'Authorization':'Bearer test'})
        handler = module.RegistryRedirect()
        redirected = handler.redirect_request(request, None, 302, 'Found', {}, 'https://cdn.example/blob')
        self.assertFalse(redirected.has_header('Authorization'))
        with self.assertRaises(ValueError): handler.redirect_request(request, None, 302, 'Found', {}, 'http://cdn.example/blob')

    def test_expired_registry_token_is_refreshed_once_for_a_get(self):
        from unittest.mock import Mock
        client = object.__new__(module.RegistryDownload)
        client.token = 'expired'
        client.opener = Mock()
        url = 'https://docker.m.daocloud.io/v2/registry.k8s.io/etcd/blobs/sha256:test'
        failure = module.urllib.error.HTTPError(url,401,'Unauthorized',{},None)
        response = io.BytesIO(b'content')
        client.opener.open.side_effect = [failure,response]
        def renew(): client.token = 'fresh'
        with patch.object(client,'_authorize',side_effect=renew) as authorize:
            self.assertIs(client._open_content(url),response)
            authorize.assert_called_once()
        self.assertEqual(client.opener.open.call_count,2)
        self.assertEqual(client.opener.open.call_args.args[0].get_header('Authorization'),'Bearer fresh')


if __name__ == '__main__':
    unittest.main()

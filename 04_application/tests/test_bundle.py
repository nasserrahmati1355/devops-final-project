"""Check that Linux/Python 3.12 builds can resolve every dependency offline."""
import email
import hashlib
import json
from pathlib import Path
import re
import unittest
import zipfile

from pip._vendor.packaging.markers import default_environment
from pip._vendor.packaging.requirements import Requirement
from pip._vendor.packaging.utils import canonicalize_name

ROOT = Path(__file__).resolve().parents[1]


def read_group(directory, lock_name):
    locked = {}
    for line in (ROOT/lock_name).read_text().splitlines():
        if not line or line.startswith('#'): continue
        match = re.fullmatch(r'([A-Za-z0-9_.-]+)==([^ ]+) --hash=sha256:([a-f0-9]{64})',line)
        if not match: raise ValueError('Invalid lock line')
        name,version,digest = match.groups()
        locked[canonicalize_name(name)] = (version,digest)
    result = {}
    for path in (ROOT/directory).glob('*.whl'):
        with zipfile.ZipFile(path) as archive:
            if archive.testzip() is not None: raise ValueError('Corrupt wheel')
            metadata = email.message_from_bytes(archive.read(next(x for x in archive.namelist() if x.endswith('.dist-info/METADATA'))))
        name = canonicalize_name(metadata['Name'])
        if name in result: raise ValueError('Duplicate wheel')
        if locked[name] != (metadata['Version'], hashlib.sha256(path.read_bytes()).hexdigest()):
            raise ValueError('Wheel differs from hashed lock')
        result[name] = metadata
    if set(result) != set(locked): raise ValueError('Missing wheel/lock entry')
    return result


class BundleTests(unittest.TestCase):
    def test_all_target_dependencies_exist_at_compatible_locked_versions(self):
        runtime = read_group('wheelhouse','requirements.lock')
        test = read_group('test-wheelhouse','requirements-test.lock')
        for name in set(runtime) & set(test):
            self.assertEqual(runtime[name]['Version'],test[name]['Version'])
        combined = dict(runtime, **test)
        target = default_environment()
        target.update(python_version='3.12',python_full_version='3.12.14',sys_platform='linux',
                      platform_system='Linux',platform_machine='x86_64',os_name='posix',
                      platform_python_implementation='CPython',implementation_version='3.12.14',extra='')
        for group in (runtime,combined):
            for package in group.values():
                for raw in package.get_all('Requires-Dist',[]):
                    requirement = Requirement(raw)
                    if requirement.marker and not requirement.marker.evaluate(target): continue
                    name = canonicalize_name(requirement.name)
                    with self.subTest(package=package['Name'],requires=raw):
                        self.assertIn(name,group)
                        self.assertIn(group[name]['Version'],requirement.specifier)

    def test_container_runtime_is_pinned_nonroot_and_keeps_build_network_offline(self):
        dockerfile=(ROOT/'Dockerfile').read_text()
        digest=json.loads((ROOT/'python-base-candidate.json').read_text())['linux_amd64_digest']
        self.assertEqual(dockerfile.count('FROM docker.io/library/python@'+digest+' AS '),2)
        self.assertIn('--no-index --find-links=/wheels --require-hashes',dockerfile)
        self.assertIn('--no-index --find-links=/test-wheels --require-hashes',dockerfile)
        self.assertIn('USER 10001:10001',dockerfile)
        self.assertTrue(dockerfile.strip().endswith('FROM runtime AS final'))
        self.assertNotIn('APP_API_TOKEN=',dockerfile)


if __name__=='__main__': unittest.main()

"""Semantic tests for runtime configuration, not real host installation tests."""
import importlib.util
from pathlib import Path
import re
import unittest
import yaml

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('runtime_filters', ROOT / 'filter_plugins/containerd_config.py')
filters = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(filters)


def fixture(version):
    plugin = 'io.containerd.grpc.v1.cri' if version == 2 else 'io.containerd.cri.v1.runtime'
    return f'''version = {version}
disabled_plugins = []
[plugins."{plugin}".containerd]
default_runtime_name = "runc"
[plugins."{plugin}".containerd.runtimes.runc]
runtime_type = "io.containerd.runc.v2"
[plugins."{plugin}".containerd.runtimes.runc.options]
SystemdCgroup = false
'''


class ImageAvailabilityTests(unittest.TestCase):
    def test_incomplete_is_never_accepted_as_complete_or_wrong_tag(self):
        name = 'registry.k8s.io/etcd:3.7.0-0'
        self.assertTrue(filters.image_ready(name + ' application/test complete (2/2) 12 unpacked', name))
        self.assertFalse(filters.image_ready(name + ' application/test incomplete (1/2) 12 unpacked', name))
        self.assertFalse(filters.image_ready(name + '-other application/test complete (2/2)', name))
        self.assertFalse(filters.image_ready('', name))


class ContainerdConfigTests(unittest.TestCase):
    def test_both_config_versions_enable_systemd_and_render_idempotently(self):
        for version in (2, 3):
            with self.subTest(version=version):
                before = fixture(version)
                self.assertFalse(filters.systemd_ready(before))
                after = filters.systemd_config(before)
                self.assertTrue(filters.systemd_ready(after))
                self.assertEqual(after, filters.systemd_config(after))

    def test_disabled_cri_is_not_silently_written(self):
        for name in ('cri', 'io.containerd.grpc.v1.cri', 'io.containerd.cri.v1.runtime'):
            text = fixture(2).replace('disabled_plugins = []', f'disabled_plugins = ["{name}"]')
            with self.assertRaisesRegex(ValueError, 'CRI must not be disabled'):
                filters.systemd_config(text)

    def test_unexpected_version_or_runtime_is_rejected(self):
        for text in (fixture(2).replace('version = 2', 'version = 99'),
                     fixture(2).replace('io.containerd.runc.v2', 'unrecognized-runtime'),
                     fixture(3).replace('default_runtime_name = "runc"', 'default_runtime_name = "other"')):
            with self.assertRaises(ValueError):
                filters.systemd_config(text)

    def test_missing_or_string_cgroup_flag_is_rejected(self):
        for text in (fixture(2).replace('SystemdCgroup = false', ''),
                     fixture(2).replace('SystemdCgroup = false', 'SystemdCgroup = "false"')):
            with self.assertRaisesRegex(ValueError, 'boolean SystemdCgroup'):
                filters.systemd_config(text)

    def test_invalid_toml_is_rejected(self):
        with self.assertRaises(ValueError):
            filters.systemd_config('not valid = [')

    def test_healthy_legacy_and_split_cri_plugins(self):
        self.assertTrue(filters.cri_ready('TYPE ID PLATFORMS STATUS\nio.containerd.grpc.v1 cri linux/amd64 ok'))
        self.assertTrue(filters.cri_ready('io.containerd.cri.v1 images - ok\nio.containerd.cri.v1 runtime linux/amd64 ok'))

    def test_missing_or_failed_cri_plugins_do_not_pass(self):
        for text in ('io.containerd.cri.v1 images - ok',
                     'io.containerd.cri.v1 images - ok\nio.containerd.cri.v1 runtime linux/amd64 error',
                     'io.containerd.grpc.v1 cri linux/amd64 error',
                     'io.containerd.snapshotter.v1 overlayfs linux/amd64 ok'):
            self.assertFalse(filters.cri_ready(text))


class SwapPersistenceTests(unittest.TestCase):
    def test_only_active_fstab_swap_entries_are_commented_once(self):
        tasks = yaml.safe_load((ROOT / 'roles/node_base/tasks/main.yml').read_text())
        replacement = next(t['ansible.builtin.replace'] for t in tasks if 'ansible.builtin.replace' in t)
        before = '# existing comment\nUUID=root / ext4 defaults 0 1\n/swapfile none swap sw 0 0\n  UUID=swap none swap defaults 0 0\n# /oldswap none swap sw 0 0\n'
        after = re.sub(replacement['regexp'], replacement['replace'], before, flags=re.MULTILINE)
        self.assertIn('UUID=root / ext4 defaults 0 1', after)
        self.assertIn('# /oldswap none swap sw 0 0', after)
        self.assertEqual(after.count('# Disabled for project kubeadm:'), 2)
        self.assertEqual(after, re.sub(replacement['regexp'], replacement['replace'], after, flags=re.MULTILINE))


if __name__ == '__main__':
    unittest.main()

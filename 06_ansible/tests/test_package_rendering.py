"""Validate generated APT/source and kubelet text, including literal-newline regressions."""
from pathlib import Path
import shlex
import unittest
import jinja2
import yaml

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = 'https://download.opensuse.org/repositories/isv:/kubernetes:/core:/stable:/v1.37/deb/'


class PackageRenderingTests(unittest.TestCase):
    def test_flat_apt_source_has_exact_suite_and_no_components_or_escaped_newline(self):
        template = (ROOT / 'roles/kubernetes_packages/templates/kubernetes.list.j2').read_text()
        rendered = jinja2.Environment(keep_trailing_newline=True).from_string(template).render(
            kubernetes_repository=REPOSITORY)
        self.assertTrue(rendered.endswith('\n'))
        self.assertEqual(len(rendered.splitlines()), 1)
        self.assertNotIn('\\n', rendered)
        self.assertEqual(shlex.split(rendered), [
            'deb', '[arch=amd64', 'signed-by=/etc/apt/keyrings/rahmati-kubernetes.asc]',
            REPOSITORY, '/'])

    def test_kubelet_ip_is_an_exact_argument_without_literal_backslash_suffix(self):
        tasks = yaml.safe_load((ROOT / 'roles/kubernetes_packages/tasks/main.yml').read_text())
        task = next(t for t in tasks if t['name'] == 'Select the verified private address for the later kubelet')
        for ip in ('10.20.30.100', '10.20.30.234'):
            rendered = jinja2.Environment(keep_trailing_newline=True).from_string(
                task['ansible.builtin.copy']['content']).render(node_ip=ip)
            self.assertEqual(rendered, 'KUBELET_EXTRA_ARGS=--node-ip=' + ip + '\n')

    def test_repair_checks_source_without_updating_indexes_or_installing_packages(self):
        play = yaml.safe_load((ROOT / 'repair_kubernetes_source.yml').read_text())[0]
        commands = [t.get('ansible.builtin.command') for t in play['tasks'] if 'ansible.builtin.command' in t]
        self.assertEqual(commands, ['apt-cache policy kubeadm'])
        self.assertFalse(any('ansible.builtin.apt' in t for t in play['tasks']))


if __name__ == '__main__':
    unittest.main()

"""Configuration and credential-boundary checks without bootstrapping a cluster."""
import importlib.util
import hashlib
import json
from pathlib import Path
import unittest
import ipaddress
import yaml
import jinja2

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('cluster_runtime_filters', ROOT/'filter_plugins/containerd_config.py')
filters = importlib.util.module_from_spec(spec); spec.loader.exec_module(filters)


def config_fixture(version, quote):
    runtime = 'io.containerd.cri.v1.runtime' if version == 3 else 'io.containerd.grpc.v1.cri'
    image = 'io.containerd.cri.v1.images' if version == 3 else runtime
    image_section = f'  [plugins.{quote}{image}{quote}.pinned_images]' if version == 3 else f'[plugins.{quote}{image}{quote}]'
    key = 'sandbox' if version == 3 else 'sandbox_image'
    return f'''version = {version}
{image_section}
    {key} = 'registry.k8s.io/pause:old'
  [plugins.{quote}{runtime}{quote}.containerd]
    default_runtime_name = 'runc'
  [plugins.{quote}{runtime}{quote}.containerd.runtimes.runc]
    runtime_type = 'io.containerd.runc.v2'
  [plugins.{quote}{runtime}{quote}.containerd.runtimes.runc.options]
    SystemdCgroup = true
'''


class BootstrapConfigurationTests(unittest.TestCase):
    def test_pod_service_and_private_networks_do_not_overlap(self):
        config = yaml.safe_load((ROOT/'vars/cluster.yml').read_text())
        networks = [ipaddress.ip_network(config['pod_cidr']),ipaddress.ip_network(config['service_cidr']),ipaddress.ip_network('10.20.30.0/24')]
        for index, network in enumerate(networks):
            for other in networks[index+1:]: self.assertFalse(network.overlaps(other))

    def test_sandbox_config_versions_quotes_indentation_and_idempotence(self):
        for version in (2,3):
            for quote in ('"', "'"):
                original = config_fixture(version, quote)
                updated = filters.sandbox_config(original,'registry.k8s.io/pause:3.10.2')
                self.assertEqual(filters.sandbox_image(updated),'registry.k8s.io/pause:3.10.2')
                self.assertTrue(filters.systemd_ready(updated))
                self.assertEqual(updated,filters.sandbox_config(updated,'registry.k8s.io/pause:3.10.2'))
        with self.assertRaises(ValueError): filters.sandbox_config(original,'some/other:latest')

    def test_bootstrap_configs_use_private_ips_ca_pin_and_offline_policy(self):
        env=jinja2.Environment(keep_trailing_newline=True)
        values=dict(node_ip='10.20.30.100', inventory_hostname='rahmatik8smaster01',
                    ansible_host='95.38.186.205',cluster_name='rahmati-devops',
                    kubernetes_version='v1.37.4',cluster_endpoint='10.20.30.100:6443',
                    pod_cidr='10.244.0.0/16',service_cidr='10.96.0.0/12')
        docs=list(yaml.safe_load_all(env.from_string((ROOT/'templates/kubeadm-init.yml.j2').read_text()).render(**values)))
        self.assertEqual(docs[0]['localAPIEndpoint']['advertiseAddress'],values['node_ip'])
        self.assertEqual(docs[0]['bootstrapTokens'],[{'ttl':'30m'}])
        self.assertEqual(docs[0]['nodeRegistration']['imagePullPolicy'],'Never')
        self.assertIn(values['ansible_host'],docs[1]['apiServer']['certSANs'])
        self.assertEqual(docs[1]['controlPlaneEndpoint'],values['cluster_endpoint'])
        self.assertEqual(docs[2]['cgroupDriver'],'systemd')
        values.update(node_ip='10.20.30.234',inventory_hostname='rahmatik8sworker01',
                      bootstrap_token={'stdout':'abcdef.0123456789abcdef'},cluster_ca_hash={'stdout':'a'*64})
        join=yaml.safe_load(env.from_string((ROOT/'templates/kubeadm-join.yml.j2').read_text()).render(**values))
        self.assertEqual(join['discovery']['bootstrapToken']['caCertHashes'],['sha256:'+'a'*64])
        self.assertNotIn('unsafeSkipCAVerification',join['discovery']['bootstrapToken'])
        self.assertEqual(join['nodeRegistration']['imagePullPolicy'],'Never')

    def test_vendored_flannel_matches_lock_private_interface_and_never_pull(self):
        lock=json.loads((ROOT/'files/flannel-lock.json').read_text())
        raw=(ROOT/'files/kube-flannel.yml').read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),lock['rendered_manifest_sha256'])
        docs=list(yaml.safe_load_all(raw))
        ds=next(x for x in docs if x.get('kind')=='DaemonSet')['spec']['template']['spec']
        self.assertTrue(ds['hostNetwork'])
        self.assertIn('--iface=eth0',ds['containers'][0]['args'])
        self.assertEqual({c['image'] for c in ds['containers']+ds['initContainers']},{r['name'] for r in lock['images']})
        self.assertTrue(all(c['imagePullPolicy']=='Never' for c in ds['containers']+ds['initContainers']))
        config=next(x for x in docs if x.get('kind')=='ConfigMap')
        self.assertEqual(json.loads(config['data']['net-conf.json'])['Network'],'10.244.0.0/16')

    def test_join_credentials_are_hidden_and_cleaned_in_always_block(self):
        plays=yaml.safe_load((ROOT/'bootstrap_cluster.yml').read_text())
        worker=next(p for p in plays if p['hosts']=='workers')['tasks'][0]
        for task in worker['block']:
            if task['name']!='Compute the control-plane CA public-key pin':
                self.assertTrue(task.get('no_log'),task['name'])
        self.assertEqual(worker['always'][0]['ansible.builtin.file']['state'],'absent')
        self.assertTrue(worker['always'][1]['no_log'])
        for play in plays:
            self.assertTrue(play['any_errors_fatal'])


if __name__=='__main__': unittest.main()

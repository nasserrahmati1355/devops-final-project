"""Preserve both-hop authentication and known-host checking on the private route."""
from pathlib import Path
import shlex
import unittest
import yaml
import jinja2

ROOT=Path(__file__).resolve().parents[1]


class PrivateWorkerRouteTests(unittest.TestCase):
    def test_worker_route_preserves_public_host_key_alias_and_local_key_auth(self):
        inventory=yaml.safe_load((ROOT/'inventory/hosts.yml').read_text())
        groups=inventory['all']['children']['k8s']['children']
        master=groups['control_plane']['hosts']['rahmatik8smaster01']
        worker=groups['workers']['hosts']['rahmatik8sworker01']
        self.assertEqual(master['ansible_host'],'95.38.186.205')
        self.assertEqual(worker['ansible_host'],'10.20.30.234')
        self.assertEqual(worker['node_public_ip'],'95.38.177.1')
        env=jinja2.Environment();env.filters['quote']=shlex.quote
        env.globals['lookup']=lambda plugin,name:'/home/naser'
        rendered=env.from_string(worker['ansible_ssh_common_args']).render()
        args=shlex.split(rendered)
        self.assertIn('HostKeyAlias=95.38.177.1',args)
        self.assertIn('StrictHostKeyChecking=yes',args)
        self.assertIn('ForwardAgent=no',args)
        proxy=next(x.removeprefix('ProxyCommand=') for x in args if x.startswith('ProxyCommand='))
        hop=shlex.split(proxy)
        self.assertEqual(hop[hop.index('-i')+1],'/home/naser/.ssh/devops-final-project')
        self.assertEqual(hop[hop.index('-W')+1],'%h:%p')
        self.assertIn('StrictHostKeyChecking=yes',hop)
        self.assertIn('ForwardAgent=no',hop)
        self.assertIn('BatchMode=yes',hop)
        self.assertEqual(hop[-1],'root@95.38.186.205')

    def test_public_identity_is_independent_of_the_ssh_transport_address(self):
        env=jinja2.Environment()
        values=dict(node_ip='10.20.30.100',ansible_host='10.20.30.100',node_public_ip='95.38.186.205',
                    inventory_hostname='rahmatik8smaster01',cluster_name='rahmati-devops',
                    kubernetes_version='v1.37.4',cluster_endpoint='10.20.30.100:6443',
                    pod_cidr='10.244.0.0/16',service_cidr='10.96.0.0/12')
        docs=list(yaml.safe_load_all(env.from_string((ROOT/'templates/kubeadm-init.yml.j2').read_text()).render(**values)))
        self.assertIn('95.38.186.205',docs[1]['apiServer']['certSANs'])
        tasks=yaml.safe_load((ROOT/'tasks/cluster_node.yml').read_text())
        marker=next(t['ansible.builtin.set_fact']['intended_cluster_marker'] for t in tasks if 'ansible.builtin.set_fact' in t and 'intended_cluster_marker' in t['ansible.builtin.set_fact'])
        rendered=env.from_string(marker['admin_public_ip']).render(**values)
        self.assertEqual(rendered,'95.38.186.205')


if __name__=='__main__': unittest.main()

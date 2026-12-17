"""Reject misleading or unsafe network test results before reporting success."""
import copy
import importlib.util
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import yaml
from jinja2 import Environment, StrictUndefined
from jinja2.nativetypes import NativeEnvironment

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('smoke_checks',ROOT/'filter_plugins/smoke_checks.py')
checks=importlib.util.module_from_spec(spec);spec.loader.exec_module(checks)


def pods():
    return {'items':[{
        'kind':'Pod','metadata':{'name':name,'namespace':checks.NAMESPACE,
            'labels':{'app.kubernetes.io/managed-by':checks.OWNER}},
        'spec':{'nodeName':node},
        'status':{'podIP':'10.244.%s.5'%i,'conditions':[{'type':'Ready','status':'True'}]}
    } for i,(name,node) in enumerate(checks.PODS.items())]}


class SmokeTests(unittest.TestCase):
    def test_evidence_uses_source_host_facts_without_injected_or_delegate_facts(self):
        play=yaml.safe_load((ROOT/'smoke_network.yml').read_text())[1]
        task=next(t for t in play['tasks'] if t['name']=='Save non-secret network test evidence on AlmaLinux')
        env=NativeEnvironment(undefined=StrictUndefined)
        env.filters['to_nice_json']=json.dumps
        rendered=env.from_string(task['ansible.builtin.copy']['content']).render(
            inventory_hostname='rahmatik8smaster01',ansible_facts={},
            hostvars={'rahmatik8smaster01':{'ansible_facts':{'date_time':{'iso8601':'2026-12-17T12:34:56Z'}}}},
            smoke_node_evidence=[{'name':'rahmatik8smaster01','ready':True}],
            smoke_endpoints={'smoke-master':'10.244.0.5','smoke-worker':'10.244.1.5'},
            smoke_dns={'results':[{'stdout':'10.96.0.1'}]},
            smoke_http_plan=[{'source':'smoke-master','target':'smoke-worker'}],
            smoke_http={'results':[{'stdout':'rahmati-smoke-worker'}]},
            smoke_payload={'results':[{'stdout':'payload-bytes=32768'}]})
        result=json.loads(rendered) if isinstance(rendered,str) else rendered
        self.assertEqual(result['timestamp_utc'],'2026-12-17T12:34:56Z')
        self.assertEqual(result['http_results'],['rahmati-smoke-worker'])
        self.assertEqual(result['payload_results'],['payload-bytes=32768'])
        self.assertTrue(result['test_resources_removed'])

    def normalize_prior_objects(self,stdout):
        play=yaml.safe_load((ROOT/'smoke_network.yml').read_text())[1]
        task=next(t for t in play['tasks'] if t['name']=='Normalize absent probe resources to an empty list')
        env=NativeEnvironment(undefined=StrictUndefined)
        env.filters['from_json']=json.loads
        return env.from_string(task['ansible.builtin.set_fact']['prior_smoke_inventory']).render(prior_smoke_objects={'stdout':stdout})

    def test_absent_kubectl_objects_are_safe_and_do_not_trigger_pod_deletion(self):
        play=yaml.safe_load((ROOT/'smoke_network.yml').read_text())[1]
        removal=next(t for t in play['tasks'] if t['name']=='Remove only old owned probe pods so the test starts fresh')
        env=NativeEnvironment(undefined=StrictUndefined)
        for stdout in ('','\n  \t','{"items": []}'):
            with self.subTest(stdout=stdout):
                inventory=self.normalize_prior_objects(stdout)
                self.assertEqual(inventory,{'items':[]})
                self.assertTrue(checks.owned_objects(inventory))
                should_remove=env.from_string('{{ '+removal['when']+' }}').render(prior_smoke_inventory=inventory)
                self.assertIs(should_remove,False)

    def test_nonempty_inventory_is_preserved_and_foreign_resources_still_rejected(self):
        inventory=pods()
        normalized=self.normalize_prior_objects(json.dumps(inventory))
        self.assertEqual(normalized,inventory)
        self.assertTrue(checks.owned_objects(normalized))
        inventory['items'][0]['metadata']['labels']={}
        with self.assertRaises(ValueError):
            checks.owned_objects(self.normalize_prior_objects(json.dumps(inventory)))

    def test_nonempty_invalid_json_or_schema_is_not_treated_as_absence(self):
        with self.assertRaises(ValueError): self.normalize_prior_objects('not JSON')
        for stdout in ('{}','{"items":null}'):
            with self.subTest(stdout=stdout),self.assertRaises(ValueError):
                checks.owned_objects(self.normalize_prior_objects(stdout))

    def test_docker_hub_mirror_uses_registry_relative_repository(self):
        import sys
        sys.path.insert(0,str(ROOT))
        from collect_kubernetes_images import RegistryDownload
        with patch.object(RegistryDownload,'_authorize'):
            mirror=RegistryDownload('docker.io/library/busybox',ROOT)
            self.assertEqual(mirror.repository,'library/busybox')
            self.assertEqual(RegistryDownload('registry.k8s.io/pause',ROOT).repository,'registry.k8s.io/pause')

    def test_traffic_cases_cross_nodes_and_expect_destination_identity(self):
        cases=checks.http_cases(pods())
        self.assertEqual(len(cases),4)
        self.assertEqual({x['source'] for x in cases},set(checks.PODS))
        for case in cases:
            self.assertNotEqual(case['source'],case['target'])
            self.assertEqual(case['expected'],'rahmati-'+case['target'])
        self.assertEqual(sum('.svc.cluster.local:8080/' in x['url'] for x in cases),2)

    def test_foreign_or_malformed_objects_are_not_owned(self):
        for mutation in ('namespace','label','name','kind','missing-list'):
            document=pods();row=document['items'][0]
            if mutation=='namespace': row['metadata']['namespace']='default'
            if mutation=='label': row['metadata']['labels']={}
            if mutation=='name': row['metadata']['name']='application'
            if mutation=='kind': row['kind']='Deployment'
            if mutation=='missing-list': document={}
            with self.subTest(mutation=mutation),self.assertRaises(ValueError):
                checks.owned_objects(document)

    def test_ready_pod_checks_refuse_wrong_node_host_network_bad_ip_and_duplicates(self):
        for mutation in ('node','host','ip','duplicate','unready','service'):
            document=pods();row=document['items'][0]
            if mutation=='node': row['spec']['nodeName']='rahmatik8sworker01'
            if mutation=='host': row['spec']['hostNetwork']=True
            if mutation=='ip': row['status']['podIP']='10.20.30.100'
            if mutation=='duplicate': row['status']['podIP']=document['items'][1]['status']['podIP']
            if mutation=='unready': row['status']['conditions'][0]['status']='False'
            if mutation=='service': row['kind']='Service'
            with self.subTest(mutation=mutation),self.assertRaises(ValueError):
                checks.pod_endpoints(document)

    def test_nodes_must_match_private_identities_version_and_ready_status(self):
        expected={'rahmatik8smaster01':'10.20.30.100','rahmatik8sworker01':'10.20.30.234'}
        document={'items':[{'metadata':{'name':name},'status':{
            'addresses':[{'type':'InternalIP','address':ip}],
            'nodeInfo':{'kubeletVersion':'v1.37.4'},
            'conditions':[{'type':'Ready','status':'True'}]}} for name,ip in expected.items()]}
        self.assertEqual(len(checks.cluster_nodes(document,expected)),2)
        for field,value in [('ip','95.38.186.205'),('version','v1.38.0'),('ready','False')]:
            invalid=copy.deepcopy(document);status=invalid['items'][0]['status']
            if field=='ip': status['addresses'][0]['address']=value
            if field=='version': status['nodeInfo']['kubeletVersion']=value
            if field=='ready': status['conditions'][0]['status']=value
            with self.subTest(field=field),self.assertRaises(ValueError): checks.cluster_nodes(invalid,expected)

    def test_rendered_probes_use_distinct_nodes_and_only_internal_services(self):
        env=Environment(undefined=StrictUndefined)
        lock=json.loads((ROOT/'files/flannel-lock.json').read_text())
        image=next(x for x in lock['images'] if x['name']=='ghcr.io/flannel-io/flannel:v0.28.11')
        handler=(ROOT/'files/smoke-http.sh').read_text()
        objects=list(yaml.safe_load_all(env.from_string((ROOT/'templates/smoke-probes.yml.j2').read_text()).render(smoke_probe_image=image,smoke_http_handler=handler)))
        self.assertEqual(len(objects),4)
        probes=[o for o in objects if o['kind']=='Pod']
        self.assertEqual({p['spec']['nodeSelector']['kubernetes.io/hostname'] for p in probes},set(checks.PODS.values()))
        for pod in probes:
            self.assertFalse(pod['spec']['automountServiceAccountToken'])
            self.assertTrue(pod['spec']['securityContext']['runAsNonRoot'])
            container=pod['spec']['containers'][0]
            self.assertEqual(container['image'],image['name'])
            self.assertEqual(container['imagePullPolicy'],'Never')
            self.assertEqual(container['securityContext']['capabilities']['drop'],['ALL'])
            self.assertIn('nc -ll -p 8080 -e /bin/busybox timeout 10 /bin/sh',container['args'][0])
            self.assertNotIn('/bin/busybox httpd',container['args'][0])
            embedded=container['args'][0].split("<<'RAHMATI_HTTP'\n",1)[1].split('\nRAHMATI_HTTP',1)[0]
            self.assertEqual(embedded.strip(),handler.strip())
        self.assertTrue(all(s['spec']['type']=='ClusterIP' for s in objects if s['kind']=='Service'))

    def test_cleanup_is_explicit_and_follows_result_assertions(self):
        plays=yaml.safe_load((ROOT/'smoke_network.yml').read_text());play=plays[1]
        self.assertEqual(set(play['vars']['smoke_objects']),{'pod/smoke-master','pod/smoke-worker','service/smoke-master','service/smoke-worker'})
        tasks=play['tasks'];names=[t['name'] for t in tasks]
        cleanup=names.index('Remove only the four owned test pods and services after all checks pass')
        self.assertGreater(cleanup,names.index('Require both payload transfers to report the full size'))
        self.assertGreater(cleanup,names.index('Refuse to overwrite or delete foreign objects'))
        for task in tasks:
            argv=task.get('ansible.builtin.command',{}).get('argv','')
            self.assertNotIn('delete namespace',str(argv))

    def test_playbook_shell_fragments_do_not_collide_with_jinja_delimiters(self):
        env=Environment(undefined=StrictUndefined)
        document=yaml.safe_load((ROOT/'smoke_network.yml').read_text())
        def walk(value):
            if isinstance(value,str): env.parse(value)
            elif isinstance(value,list):
                for child in value: walk(child)
            elif isinstance(value,dict):
                for child in value.values(): walk(child)
        walk(document)
        script=document[1]['vars']['payload_probe_script']
        self.assertEqual(env.from_string(script).render().strip(),script.strip())

    def test_probe_staging_reuses_verified_cluster_bundle_without_network_collection(self):
        first=yaml.safe_load((ROOT/'smoke_network.yml').read_text())[0]
        preflight=first['pre_tasks'][0]['ansible.builtin.command']['argv']
        self.assertTrue(preflight[1].endswith('/collect_cluster_assets.py'))
        self.assertEqual(preflight[-1],'--verify-only')
        includes=[x for x in first['tasks'] if 'ansible.builtin.include_tasks' in x]
        self.assertEqual(len(includes),1)
        self.assertIn('flannel_bundle.images',includes[0]['loop'])
        self.assertIn('ghcr.io/flannel-io/flannel:v0.28.11',includes[0]['loop'])
        self.assertTrue(includes[0]['vars']['image_archive_directory'].endswith('/artifacts/cluster/images'))


GIT_BASH=Path('C:/Program Files/Git/bin/bash.exe')
BASH=str(GIT_BASH) if GIT_BASH.is_file() else shutil.which('bash')


@unittest.skipUnless(BASH,'Bash required for isolated HTTP response tests')
class ProbeHandlerTests(unittest.TestCase):
    def response(self,request):
        with tempfile.TemporaryDirectory() as directory:
            directory=Path(directory);www=directory/'www';www.mkdir()
            (www/'index.html').write_bytes(b'rahmati-smoke-worker\n')
            (www/'payload.txt').write_bytes(b'0'*32768)
            helper=directory/'busybox';helper.write_bytes(b'#!/bin/sh\nexec "$@"\n');helper.chmod(0o755)
            script=(ROOT/'files/smoke-http.sh').read_text().replace('/tmp/www',shlex.quote(www.as_posix())).replace('/bin/busybox',shlex.quote(helper.as_posix()))
            handler=directory/'handler.sh';handler.write_bytes(script.encode())
            return subprocess.run([BASH,handler.as_posix()],input=request,capture_output=True,timeout=10)

    def test_http_response_drains_headers_and_sends_exact_destination_body(self):
        result=self.response(b'GET /index.html HTTP/1.1\r\nHost: smoke\r\nConnection: close\r\n\r\n')
        self.assertEqual(result.returncode,0,result.stderr)
        headers,body=result.stdout.split(b'\r\n\r\n',1)
        self.assertTrue(headers.startswith(b'HTTP/1.1 200 OK'))
        self.assertIn(b'Content-Length: '+str(len(body)).encode(),headers)
        self.assertEqual(body,b'rahmati-smoke-worker\n')

    def test_payload_preserves_all_32768_bytes(self):
        result=self.response(b'GET /payload.txt HTTP/1.1\r\nHost: smoke\r\n\r\n')
        self.assertEqual(result.returncode,0,result.stderr)
        headers,body=result.stdout.split(b'\r\n\r\n',1)
        self.assertIn(b'Content-Length: 32768',headers)
        self.assertEqual(body,b'0'*32768)

    def test_other_paths_and_methods_do_not_read_arbitrary_files(self):
        for request in (b'GET /../../etc/passwd HTTP/1.1\r\n\r\n',b'POST /index.html HTTP/1.1\r\n\r\n'):
            result=self.response(request)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(result.stdout,b'HTTP/1.1 404 Not Found\r\nContent-Length: 0\r\nConnection: close\r\n\r\n')

    def test_excessive_headers_are_rejected(self):
        result=self.response(b'GET /index.html HTTP/1.1\r\n'+b'X: value\r\n'*129+b'\r\n')
        self.assertNotEqual(result.returncode,0)
        self.assertEqual(result.stdout,b'')


if __name__=='__main__': unittest.main()

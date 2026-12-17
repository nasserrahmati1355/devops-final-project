"""No credentials or network calls. Run python3 -m unittest discover -s tests."""
import base64
import copy
import hashlib
import importlib.util
import json
import io
import urllib.error
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location('arvan_infra', Path(__file__).resolve().parents[1] / 'library/arvan_infra.py')
m = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(m)
KEY_BYTES = b'synthetic-test-public-key-no-private-material'
FINGERPRINT = 'SHA256:' + base64.b64encode(hashlib.sha256(KEY_BYTES).digest()).decode().rstrip('=')


def config():
    return dict(availability_zone=m.ZONE, flavor_id='eco-2-2-0', disk_gib=30,
        image_id='bffe688a-190b-41de-b038-dd9fe4f3270c', ssh_key_name='devopsfinalproject',
        ssh_fingerprint=FINGERPRINT, private_cidr='10.20.30.0/24', network_name='rahmati-devops-private',
        server_names=['rahmatik8smaster01', 'rahmatik8sworker01'],
        admin_allowed_cidrs=['51.81.168.118/32', '77.237.76.83/32', '91.92.130.250/32', '93.118.140.167/32'],
        max_daily_compute_irr=934560)


class FakeAPI:
    def __init__(self):
        self.posts = []
        self.networks = []
        self.firewalls = []
        self.servers = []
        self.price = 467280
        self.fail_path = None
        self.unknown_servers = False

    def listing(self, path, legacy=False):
        if path == '/availability-zones':
            return [dict(code=m.ZONE, state='UP', region='ir-central1')]
        if path == '/flavors':
            return [dict(availabilityZone=m.ZONE, id='eco-2-2-0', cpuCores=2,
                         memoryMegaBytes=2048, diskGigaBytes=30, pricePerDay=self.price)]
        if path == '/images':
            return [dict(availabilityZone=m.ZONE, id=config()['image_id'], status='ACTIVE', osVersion='24.04')]
        if path == '/networks':
            assert legacy
            return copy.deepcopy(self.networks)
        if path == '/firewalls':
            return copy.deepcopy(self.firewalls)
        if path == '/securities':
            assert legacy
            return [dict(id=f['id'], name=f['name'], real_name=f['name'], default=False, readonly=False)
                    for f in self.firewalls]
        if path == '/servers':
            assert legacy
            if self.unknown_servers:
                raise m.InfraError('Unknown server envelope')
            return copy.deepcopy(self.servers)
        raise AssertionError(path)

    def request(self, method, url, body=None):
        if method == 'GET':
            if '/ssh-keys/' in url:
                return {'data': dict(name='devopsfinalproject', public_key='ssh-ed25519 ' + base64.b64encode(KEY_BYTES).decode())}
            firewall_id = url.rsplit('/', 1)[1]
            return {'data': copy.deepcopy(next(f for f in self.firewalls if f['id'] == firewall_id))}
        assert method == 'POST'
        path = url[len(m.V3):]
        self.posts.append((path, copy.deepcopy(body)))
        if path == self.fail_path:
            raise m.InfraError('Ambiguous POST timeout')
        if path == '/networks':
            start, end = body['dhcpRange'].split(',')
            self.networks.append(dict(id='net-1', name=body['name'], description='',
                shared=False, **{'router:external': None},
                subnets=[dict(id='subnet-1', network_id='net-1', name=body['name'], description=body['description'],
                              cidr=body['cidr'], enable_dhcp=True, gateway_ip=None,
                              allocation_pools=[dict(start=start, end=end)])]))
            return {'data': {'networkId': 'net-1', 'id': 'subnet-1'}}
        if path == '/firewalls':
            baseline = [dict(type='EGRESS', version=version, protocol='', srcDest='', portStart=0, portEnd=0)
                        for version in ('IPV4', 'IPV6')]
            f = dict(id='fw-' + str(len(self.firewalls)), name=body['name'], availabilityZone=m.ZONE,
                     default=False, readOnly=False, rules=baseline)
            self.firewalls.append(f)
            return {'data': {'id': f['id']}}
        if path.endswith('/rules'):
            f = next(f for f in self.firewalls if f['id'] == path.split('/')[2])
            full_range = body['protocol'] in ('TCP', 'UDP') and (body.get('portMin'), body.get('portMax')) == (1, 65535)
            f['rules'].append(dict(type=body['direction'], version='IPv4', protocol={'ANY': '0', 'TCP': '6', 'UDP': '17'}.get(body['protocol'], body['protocol']),
                srcDest=body['remoteIp'], portStart=0 if full_range else body.get('portMin'),
                portEnd=0 if full_range else body.get('portMax')))
            return {'data': {'id': 'rule-' + str(len(f['rules']))}}
        if path == '/servers':
            firewall = next(f for f in self.firewalls if f['id'] == body['firewallNames'][0])
            self.servers.append(dict(id='vm-' + str(len(self.servers)), name=body['name'],
                flavor={'id': body['flavorId']}, image={'id': body['imageId']}, key_name=body['sshKeyName'],
                networks=body['networkIds'], security_groups=[{'id': firewall['id'], 'name': firewall['name']},
                                                            {'id': firewall['id'], 'name': firewall['name']}],
                status='ACTIVE', task_state=None, password='MUST_NOT_BE_RETURNED',
                addresses={'public': [{'addr': '51.81.168.100'}], 'private': [{'addr': '10.20.30.10'}]}))
            return {'data': {'id': self.servers[-1]['id']}}
        raise AssertionError(path)


class InfrastructureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.api = FakeAPI()
        self.cfg = config()

    def engine(self):
        return m.Provisioner(self.api, copy.deepcopy(self.cfg), self.tmp.name)

    def provision(self):
        engine = self.engine()
        return engine.apply(engine.plan()['plan_sha256'])

    def test_plan_has_no_posts_and_quotes_two_instances(self):
        result = self.engine().plan()
        self.assertEqual(result['plan']['daily_compute_irr'], 934560)
        self.assertEqual(self.api.posts, [])
        self.assertEqual(len(result['plan_sha256']), 64)

    def test_new_admin_ip_adds_only_three_scoped_rules_to_existing_vms(self):
        engine = self.engine()
        engine.apply(engine.plan()['plan_sha256'])
        count = len(self.api.posts)
        self.cfg['admin_allowed_cidrs'].append('147.135.40.97/32')
        engine = self.engine(); planned = engine.plan()
        self.assertEqual(sorted(planned['plan']['operations']), sorted([
            'add 2 firewall rules to rahmati-devops-master',
            'add 1 firewall rules to rahmati-devops-worker']))
        engine.apply(planned['plan_sha256'])
        delta = self.api.posts[count:]
        self.assertEqual(len(delta), 3)
        self.assertTrue(all(path.endswith('/rules') for path, body in delta))
        self.assertTrue(all(body['remoteIp']=='147.135.40.97/32' and body['protocol']=='TCP' for path,body in delta))
        self.assertEqual(sorted(body['portMin'] for path,body in delta),[22,22,6443])
        self.assertEqual(len(self.api.servers),2)
        self.assertEqual(len(self.api.networks),1)
        count = len(self.api.posts)
        engine = self.engine(); empty = engine.plan()
        self.assertFalse(empty['needs_changes'])
        engine.apply(empty['plan_sha256'])
        self.assertEqual(len(self.api.posts),count)

    def test_admin_allowlist_rejects_empty_duplicate_and_excessive_lists(self):
        for admins in ([], config()['admin_allowed_cidrs'] * 2, ['8.8.8.%d/32' % n for n in range(1,18)], '147.135.40.97/32'):
            cfg = config(); cfg['admin_allowed_cidrs'] = admins
            with self.assertRaises(m.InfraError): m.validate_config(cfg)

    def test_network_request_contains_validated_allocation_pool(self):
        self.assertEqual(m.network_payload(self.cfg)['dhcpRange'], '10.20.30.10,10.20.30.250')
        self.cfg['dhcp_start'] = '10.20.31.10'
        with self.assertRaises(m.InfraError):
            m.validate_config(self.cfg)

    def test_dhcp_pool_drift_is_rejected(self):
        self.provision()
        self.api.networks[0]['subnets'][0]['allocation_pools'][0]['end'] = '10.20.30.254'
        with self.assertRaisesRegex(m.InfraError, 'allocation pool'):
            self.engine().plan()

    def test_apply_and_repeat_are_idempotent(self):
        result = self.provision()
        self.assertTrue(result['changed'])
        self.assertEqual(len(self.api.servers), 2)
        self.assertEqual(len(self.api.networks), 1)
        self.assertEqual(len(self.api.firewalls), 2)
        self.assertNotIn('MUST_NOT_BE_RETURNED', json.dumps(result))
        count = len(self.api.posts)
        engine = self.engine()
        repeated = engine.apply(engine.plan()['plan_sha256'])
        self.assertFalse(repeated['changed'])
        self.assertEqual(len(self.api.posts), count)
        self.assertFalse(list(Path(self.tmp.name).glob('pending-*.json')))

    def test_web_access_only_worker_and_api_only_admins_on_master(self):
        for role in ['master', 'worker']:
            rules = m.desired_rules(self.cfg, role)
            internet_ingress = [r for r in rules if r['direction'] == 'INGRESS' and r['remoteIp'] == '0.0.0.0/0']
            self.assertEqual({r['portMin'] for r in internet_ingress}, {80, 443} if role == 'worker' else set())
            api_rules = [r for r in rules if r.get('portMin') == 6443]
            self.assertEqual(len(api_rules), 4 if role == 'master' else 0)
            self.assertTrue(all(r['remoteIp'].endswith('/32') for r in api_rules))
            self.assertEqual(sum(r.get('portMin') == 22 for r in rules), 4)

    def test_budget_increase_stops_before_posts(self):
        self.api.price += 1
        with self.assertRaisesRegex(m.InfraError, 'exceeds'):
            self.engine().plan()
        self.assertFalse(self.api.posts)

    def test_stale_review_hash_stops_before_posts(self):
        engine = self.engine()
        with self.assertRaisesRegex(m.InfraError, 'approval hash'):
            engine.apply('0' * 64)
        self.assertFalse(self.api.posts)

    def test_changed_admins_invalidate_review(self):
        approved = self.engine().plan()['plan_sha256']
        self.cfg['admin_allowed_cidrs'][0] = '8.8.8.8/32'
        with self.assertRaises(m.InfraError):
            self.engine().apply(approved)
        self.assertFalse(self.api.posts)

    def test_wrong_key_stops_plan(self):
        self.cfg['ssh_fingerprint'] = 'SHA256:' + 'A' * 43
        with self.assertRaisesRegex(m.InfraError, 'fingerprint differs'):
            self.engine().plan()

    def test_duplicate_server_name_stops_plan(self):
        self.api.servers = [{'name': self.cfg['server_names'][0]}] * 2
        with self.assertRaisesRegex(m.InfraError, 'Duplicate'):
            self.engine().plan()

    def test_overlapping_network_stops_plan(self):
        self.api.networks.append(dict(name='unrelated', subnets=[dict(cidr='10.20.0.0/16')]))
        with self.assertRaisesRegex(m.InfraError, 'overlaps'):
            self.engine().plan()

    def test_foreign_network_name_collision_stops(self):
        self.api.networks.append(dict(id='foreign-net', name=self.cfg['network_name'], description='someone else',
            subnets=[dict(network_id='foreign-net', name=self.cfg['network_name'], description='someone else')]))
        with self.assertRaisesRegex(m.InfraError, 'ownership marker'):
            self.engine().plan()

    def test_subnet_marker_is_accepted_without_recreating_network(self):
        self.provision()
        self.assertEqual(self.api.networks[0]['description'], '')
        count = len(self.api.posts)
        plan = self.engine().plan()
        self.assertFalse(plan['needs_changes'])
        self.assertEqual(len(self.api.posts), count)

    def test_subnet_marker_must_belong_to_same_network(self):
        self.provision()
        self.api.networks[0]['subnets'][0]['network_id'] = 'another-network'
        with self.assertRaisesRegex(m.InfraError, 'ownership marker'):
            self.engine().plan()

    def test_network_level_marker_remains_supported(self):
        self.provision()
        self.api.networks[0]['description'] = m.MARKER
        self.api.networks[0]['subnets'][0]['description'] = ''
        self.assertFalse(self.engine().plan()['needs_changes'])

    def test_null_external_metadata_on_verified_unshared_network_is_accepted(self):
        self.provision()
        self.assertIsNone(self.api.networks[0]['router:external'])
        self.assertIs(self.api.networks[0]['shared'], False)
        self.assertFalse(self.engine().plan()['needs_changes'])

    def test_explicit_external_flag_is_rejected_for_every_alias(self):
        self.provision()
        for field in ('router:external', 'route:external', 'isExternal'):
            with self.subTest(field=field):
                self.api.networks[0][field] = True
                with self.assertRaisesRegex(m.InfraError, 'external flag'):
                    self.engine().plan()
                self.api.networks[0][field] = None

    def test_null_external_metadata_does_not_allow_shared_or_unknown_shared(self):
        self.provision()
        for value in (True, None, 'false', 0):
            with self.subTest(value=value):
                self.api.networks[0]['shared'] = value
                with self.assertRaisesRegex(m.InfraError, 'shared=false'):
                    self.engine().plan()

    def test_unexpected_external_metadata_type_is_rejected(self):
        self.provision()
        for value in ('false', 'unknown', 0):
            with self.subTest(value=value):
                self.api.networks[0]['router:external'] = value
                with self.assertRaisesRegex(m.InfraError, 'external flag'):
                    self.engine().plan()

    def test_unexpected_firewall_rule_not_silently_accepted(self):
        self.provision()
        self.api.firewalls[0]['rules'].append(dict(type='INGRESS', version='IPv4', protocol='TCP',
            srcDest='0.0.0.0/0', portStart=22, portEnd=22))
        with self.assertRaisesRegex(m.InfraError, 'unexpected rules'):
            self.engine().plan()

    def test_unknown_server_envelope_does_not_mean_empty(self):
        self.api.unknown_servers = True
        with self.assertRaises(m.InfraError):
            self.engine().plan()
        self.assertFalse(self.api.posts)
        with self.assertRaises(m.InfraError):
            m.data({}, list)

    def test_failed_post_is_journaled_and_not_retried(self):
        self.api.fail_path = '/networks'
        engine = self.engine()
        with self.assertRaisesRegex(m.InfraError, 'timeout'):
            engine.apply(engine.plan()['plan_sha256'])
        self.assertEqual(len(self.api.posts), 1)
        self.assertTrue(list(Path(self.tmp.name).glob('pending-*.json')))
        engine = self.engine()
        with self.assertRaisesRegex(m.InfraError, 'Unresolved request'):
            engine.apply(engine.plan()['plan_sha256'])
        self.assertEqual(len(self.api.posts), 1)

    def test_existing_server_drift_stops_without_replacement(self):
        self.provision()
        count = len(self.api.posts)
        self.api.servers[0]['flavor']['id'] = 'other-flavor'
        with self.assertRaisesRegex(m.InfraError, 'flavor differs'):
            self.engine().plan()
        self.assertEqual(len(self.api.posts), count)

    def test_missing_public_ipv4_is_not_reported_as_success(self):
        self.provision()
        for server in self.api.servers:
            server['addresses'].pop('public')
        engine = self.engine()
        count = len(self.api.posts)
        with self.assertRaisesRegex(m.InfraError, 'No public IPv4'):
            engine.apply(engine.plan()['plan_sha256'])
        self.assertEqual(len(self.api.posts), count)

    def test_ipv4_host_access_only_and_no_pod_overlap(self):
        for value in ['0.0.0.0/0', '10.0.0.1/32', '51.81.168.0/24']:
            cfg = config()
            cfg['admin_allowed_cidrs'][0] = value
            with self.assertRaises(m.InfraError):
                m.validate_config(cfg)
        self.cfg['private_cidr'] = '10.244.1.0/24'
        with self.assertRaisesRegex(m.InfraError, 'overlaps'):
            m.validate_config(self.cfg)


class ServerNameRecoveryTests(unittest.TestCase):
    setUp = InfrastructureTests.setUp
    engine = InfrastructureTests.engine
    provision = InfrastructureTests.provision

    def helper(self):
        spec = importlib.util.spec_from_file_location('server_recovery', Path(__file__).resolve().parents[1] / 'recover_server.py')
        helper = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(helper)
        helper.infra = m
        return helper

    def pending_old_server(self):
        self.provision()
        self.api.servers = []
        helper = self.helper()
        old = dict(self.cfg, server_names=helper.OLD_NAMES, ssh_key_name='devops-final-project')
        payload = m.server_payload(old, 'master', self.api.networks[0]['id'], self.api.firewalls[0]['name'])
        payload['tags'] = ['rahmati-devops-final-project', 'master']
        label = 'server:' + helper.OLD_NAMES[0]
        pending = self.engine().pending_path(label)
        pending.write_text(json.dumps(dict(operation=label, payload=payload, phase='request_started')))
        error = dict(method='POST', path='/v3/servers', http_status=422,
                     details={'errors': [dict(reason='VALIDATION_ALPHA_NUM', field=f) for f in ('name', 'sshKeyName')]})
        (Path(self.tmp.name) / 'last-api-error.json').write_text(json.dumps(error))
        return pending

    def test_old_name_pending_cannot_be_bypassed_by_new_server_names(self):
        self.pending_old_server()
        count = len(self.api.posts)
        engine = self.engine()
        with self.assertRaisesRegex(m.InfraError, 'Unresolved server request'):
            engine.apply(engine.plan()['plan_sha256'])
        self.assertEqual(len(self.api.posts), count)

    def test_exact_rejection_recovery_is_get_only_and_preserves_record(self):
        pending = self.pending_old_server()
        count = len(self.api.posts)
        self.helper().recover(self.engine())
        self.assertFalse(pending.exists())
        self.assertEqual(len(list((Path(self.tmp.name) / 'rejected-server-names').glob('*.json'))), 1)
        self.assertEqual(len(self.api.posts), count)

    def test_existing_old_server_blocks_new_name_creation(self):
        self.api.servers = [dict(name='rahmati-k8s-master-01')]
        with self.assertRaisesRegex(m.InfraError, 'previous project name'):
            self.engine().plan()
        self.assertFalse(self.api.posts)

    def test_hyphenated_configuration_rejected_locally(self):
        for field, value in [('ssh_key_name', 'devops-final-project'),
                             ('server_names', ['rahmati-k8s-master-01', 'rahmati-k8s-worker-01'])]:
            cfg = config()
            cfg[field] = value
            with self.assertRaisesRegex(m.InfraError, 'alphanumeric'):
                m.validate_config(cfg)

    def test_different_server_422_keeps_pending_journal(self):
        pending = self.pending_old_server()
        path = Path(self.tmp.name) / 'last-api-error.json'
        error = json.loads(path.read_text())
        error['details']['errors'][0]['reason'] = 'OTHER'
        path.write_text(json.dumps(error))
        count = len(self.api.posts)
        with self.assertRaises(m.InfraError):
            self.helper().recover(self.engine())
        self.assertTrue(pending.exists())
        self.assertEqual(len(self.api.posts), count)

    def test_preflight_failure_preserves_original_server_rejection(self):
        pending = self.pending_old_server()
        engine = self.engine()
        with patch.object(engine, 'plan', side_effect=m.InfraError('SSH alias missing')):
            with self.assertRaisesRegex(m.InfraError, 'SSH alias missing'):
                self.helper().recover(engine)
        snapshot = Path(self.tmp.name) / 'server-name-validation-rejection.json'
        self.assertEqual(json.loads(snapshot.read_text())['http_status'], 422)
        self.assertTrue(pending.exists())


class ExplicitRuleReplayTests(unittest.TestCase):
    setUp = InfrastructureTests.setUp
    engine = InfrastructureTests.engine
    provision = InfrastructureTests.provision

    def helper(self):
        spec = importlib.util.spec_from_file_location('private_replay', Path(__file__).resolve().parents[1] / 'retry_private_rule.py')
        helper = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(helper)
        helper.infra = m
        return helper

    def pending_tcp(self, keep_rule=False):
        self.provision()
        payload = next(r for r in m.desired_rules(self.cfg, 'master') if r['protocol'] == 'TCP' and r['remoteIp'] == self.cfg['private_cidr'])
        if not keep_rule:
            self.api.firewalls[0]['rules'] = [r for r in self.api.firewalls[0]['rules'] if m.rule_key(r) != m.rule_key(payload)]
        label = 'rule:rahmati-devops-master:' + m.digest(payload)
        pending = self.engine().pending_path(label)
        pending.write_text(json.dumps(dict(operation=label, phase='request_started', payload=payload)))
        return pending

    def test_already_present_rule_is_verified_without_post(self):
        pending = self.pending_tcp(keep_rule=True)
        count = len(self.api.posts)
        self.helper().retry_once(self.engine())
        self.assertEqual(len(self.api.posts), count)
        self.assertFalse(pending.exists())
        self.assertEqual(len(list((Path(self.tmp.name) / 'unconfirmed-private-rule-attempts').glob('*.json'))), 1)

    def test_explicit_replay_sends_one_identical_scoped_rule(self):
        pending = self.pending_tcp()
        count = len(self.api.posts)
        self.helper().retry_once(self.engine())
        self.assertEqual(len(self.api.posts), count + 1)
        path, body = self.api.posts[-1]
        self.assertTrue(path.endswith('/rules'))
        self.assertEqual((body['remoteIp'], body['protocol'], body['portMin'], body['portMax']), ('10.20.30.0/24', 'TCP', 1, 65535))
        self.assertFalse(pending.exists())
        self.assertEqual(len(self.api.servers), 2)

    def test_replay_failure_is_not_automatically_repeated(self):
        pending = self.pending_tcp()
        self.api.fail_path = '/firewalls/' + self.api.firewalls[0]['id'] + '/rules'
        count = len(self.api.posts)
        with self.assertRaises(m.InfraError):
            self.helper().retry_once(self.engine())
        self.assertEqual(len(self.api.posts), count + 1)
        self.assertTrue(pending.exists())

    def test_changed_pending_scope_is_not_replayed(self):
        pending = self.pending_tcp()
        record = json.loads(pending.read_text())
        record['payload']['remoteIp'] = '0.0.0.0/0'
        pending.write_text(json.dumps(record))
        count = len(self.api.posts)
        with self.assertRaises(m.InfraError):
            self.helper().retry_once(self.engine())
        self.assertEqual(len(self.api.posts), count)
        self.assertTrue(pending.exists())


class PrivateTransportMigrationTests(unittest.TestCase):
    setUp = InfrastructureTests.setUp
    engine = InfrastructureTests.engine
    provision = InfrastructureTests.provision

    def test_existing_vms_and_legacy_zero_rule_receive_only_four_transport_rules(self):
        self.provision()
        for firewall in self.api.firewalls:
            firewall['rules'] = [r for r in firewall['rules'] if r['srcDest'] != self.cfg['private_cidr']]
            firewall['rules'].append(dict(type='INGRESS', version='IPV4', protocol='0',
                srcDest=self.cfg['private_cidr'], portStart=0, portEnd=0))
        engine = self.engine()
        plan = engine.plan()
        self.assertEqual(plan['plan']['operations'], [
            'add 2 firewall rules to rahmati-devops-master',
            'add 2 firewall rules to rahmati-devops-worker'])
        count = len(self.api.posts)
        engine.apply(plan['plan_sha256'])
        delta = self.api.posts[count:]
        self.assertEqual(len(delta), 4)
        self.assertTrue(all(p.endswith('/rules') for p, b in delta))
        self.assertEqual({b['protocol'] for p, b in delta}, {'TCP', 'UDP'})
        self.assertTrue(all(b['remoteIp'] == self.cfg['private_cidr'] and b['portMin'] == 1
                            and b['portMax'] == 65535 for p, b in delta))
        self.assertEqual(len(self.api.servers), 2)

    def test_legacy_public_zero_ingress_is_not_accepted(self):
        self.provision()
        self.api.firewalls[0]['rules'].append(dict(type='INGRESS', version='IPV4', protocol='0',
            srcDest='0.0.0.0/0', portStart=0, portEnd=0))
        with self.assertRaisesRegex(m.InfraError, 'unexpected rules'):
            self.engine().plan()

    def test_current_private_policy_requires_explicit_tcp_and_udp(self):
        for role in ('master', 'worker'):
            private = [r for r in m.desired_rules(self.cfg, role) if r['remoteIp'] == self.cfg['private_cidr']]
            self.assertEqual({r['protocol'] for r in private}, {'TCP', 'UDP'})
            self.assertTrue(all((r['portMin'], r['portMax']) == (1, 65535) for r in private))

    def test_live_master_zero_range_and_receipt_leave_only_three_rules(self):
        self.provision()
        for role, firewall in zip(('master', 'worker'), self.api.firewalls):
            firewall['rules'] = [r for r in firewall['rules'] if not (
                r['srcDest'] == self.cfg['private_cidr'] and
                (role == 'worker' or m.rule_key(r)[2] == 'UDP'))]
        payload = next(r for r in m.desired_rules(self.cfg, 'master') if r['protocol'] == 'TCP' and r['remoteIp'] == self.cfg['private_cidr'])
        label = 'rule:rahmati-devops-master:' + m.digest(payload)
        pending = self.engine().pending_path(label)
        pending.write_text(json.dumps(dict(operation=label, payload=payload, phase='response_received', id='verified-live-shape-rule')))
        engine = self.engine()
        plan = engine.plan()
        self.assertEqual(plan['plan']['operations'], ['add 1 firewall rules to rahmati-devops-master', 'add 2 firewall rules to rahmati-devops-worker'])
        count = len(self.api.posts)
        engine.apply(plan['plan_sha256'])
        delta = self.api.posts[count:]
        self.assertEqual(len(delta), 3)
        self.assertTrue(all(p.endswith('/rules') for p, b in delta))
        self.assertFalse(pending.exists())


class DuplicateAttachmentTests(unittest.TestCase):
    setUp = InfrastructureTests.setUp
    engine = InfrastructureTests.engine
    provision = InfrastructureTests.provision

    def test_observed_duplicate_id_readback_is_idempotent(self):
        self.provision()
        groups = self.api.servers[0]['security_groups']
        self.assertEqual(len(groups), 2)
        self.assertEqual(groups[0]['id'], groups[1]['id'])
        count = len(self.api.posts)
        engine = self.engine()
        result = engine.apply(engine.plan()['plan_sha256'])
        self.assertFalse(result['changed'])
        self.assertEqual(len(self.api.posts), count)

    def test_extra_id_is_rejected_even_with_expected_duplicate_and_name(self):
        self.provision()
        self.api.servers[0]['security_groups'].append({'id': 'additional-group', 'name': self.api.firewalls[0]['name']})
        with self.assertRaisesRegex(m.InfraError, 'firewall ID differs'):
            self.engine().plan()

    def test_empty_or_malformed_attachment_still_rejected(self):
        self.provision()
        for groups in ([], None, [None], [{'name': 'unrelated'}]):
            self.api.servers[0]['security_groups'] = groups
            with self.assertRaises(m.InfraError):
                self.engine().plan()

    def test_existing_master_pending_is_reused_and_only_worker_created(self):
        self.provision()
        self.api.servers = self.api.servers[:1]
        master = self.api.servers[0]
        label = 'server:' + master['name']
        pending = self.engine().pending_path(label)
        body = m.server_payload(self.cfg, 'master', self.api.networks[0]['id'], self.api.firewalls[0]['id'])
        pending.write_text(json.dumps(dict(operation=label, phase='response_received', id=master['id'], payload=body)))
        count = len(self.api.posts)
        engine = self.engine()
        engine.apply(engine.plan()['plan_sha256'])
        created = [(p, b) for p, b in self.api.posts[count:] if p == '/servers']
        self.assertEqual(len(created), 1)
        self.assertEqual(created[0][1]['name'], self.cfg['server_names'][1])
        self.assertFalse(pending.exists())


class FirewallReferenceRecoveryTests(unittest.TestCase):
    setUp = InfrastructureTests.setUp
    engine = InfrastructureTests.engine
    provision = InfrastructureTests.provision

    def helper(self):
        spec = importlib.util.spec_from_file_location('firewall_recovery', Path(__file__).resolve().parents[1] / 'recover_server_firewall.py')
        helper = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(helper)
        helper.infra = m
        return helper

    def pending_fw_rejection(self):
        self.provision()
        self.api.servers = []
        body = m.server_payload(self.cfg, 'master', self.api.networks[0]['id'], self.api.firewalls[0]['name'])
        label = 'server:' + self.cfg['server_names'][0]
        pending = self.engine().pending_path(label)
        pending.write_text(json.dumps(dict(operation=label, phase='request_started', payload=body)))
        (Path(self.tmp.name) / 'last-api-error.json').write_text(json.dumps(dict(
            method='POST', path='/v3/servers', http_status=404, details={'errors': [{'reason': 'FW_NOTFOUND'}]})))
        return pending

    def test_vm_creation_uses_correlated_firewall_id(self):
        self.provision()
        payloads = [b for p, b in self.api.posts if p == '/servers']
        self.assertEqual([p['firewallNames'] for p in payloads], [[f['id']] for f in self.api.firewalls])

    def test_readback_accepts_id_or_legacy_exact_name_but_rejects_wrong_id(self):
        self.provision()
        self.api.servers[0]['security_groups'][0] = {'name': self.api.firewalls[0]['name']}
        self.assertFalse(self.engine().plan()['needs_changes'])
        self.api.servers[0]['security_groups'][0] = {'id': 'wrong-id', 'name': self.api.firewalls[0]['name']}
        with self.assertRaisesRegex(m.InfraError, 'firewall ID differs'):
            self.engine().plan()

    def test_fw404_recovery_is_get_only(self):
        pending = self.pending_fw_rejection()
        count = len(self.api.posts)
        self.helper().recover(self.engine())
        self.assertFalse(pending.exists())
        self.assertEqual(len(self.api.posts), count)
        self.assertEqual(len(list((Path(self.tmp.name) / 'rejected-server-firewall').glob('*.json'))), 1)

    def test_generic404_does_not_allow_recovery(self):
        pending = self.pending_fw_rejection()
        path = Path(self.tmp.name) / 'last-api-error.json'
        error = json.loads(path.read_text())
        error['details']['errors'][0]['reason'] = 'OTHER_NOTFOUND'
        path.write_text(json.dumps(error))
        with self.assertRaises(m.InfraError):
            self.helper().recover(self.engine())
        self.assertTrue(pending.exists())

    def test_missing_legacy_id_correlation_blocks_plan(self):
        self.provision()
        original = self.api.listing
        def listing(path, legacy=False):
            return [] if path == '/securities' else original(path, legacy)
        with patch.object(self.api, 'listing', side_effect=listing):
            with self.assertRaisesRegex(m.InfraError, 'could not be matched'):
                self.engine().plan()


class ServerTagRecoveryTests(unittest.TestCase):
    setUp = InfrastructureTests.setUp
    engine = InfrastructureTests.engine
    provision = InfrastructureTests.provision

    def helper(self):
        spec = importlib.util.spec_from_file_location('tag_recovery', Path(__file__).resolve().parents[1] / 'recover_server_tags.py')
        helper = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(helper)
        helper.infra = m
        return helper

    def pending_tag_rejection(self):
        self.provision()
        self.api.servers = []
        payload = m.server_payload(self.cfg, 'master', self.api.networks[0]['id'], self.api.firewalls[0]['name'])
        payload['tags'] = ['rahmati-devops-final-project', 'master']
        label = 'server:' + self.cfg['server_names'][0]
        pending = self.engine().pending_path(label)
        pending.write_text(json.dumps(dict(operation=label, payload=payload, phase='request_started')))
        error = dict(method='POST', path='/v3/servers', http_status=422,
                     details={'errors': [dict(reason='The tag name is invalid.', field='tags')]})
        (Path(self.tmp.name) / 'last-api-error.json').write_text(json.dumps(error))
        return pending

    def test_new_vm_payloads_omit_optional_inline_tags(self):
        for role in ('master', 'worker'):
            payload = m.server_payload(self.cfg, role, 'network', 'firewall')
            self.assertNotIn('tags', payload)
            self.assertEqual(payload['sshKeyName'], 'devopsfinalproject')

    def test_tag_recovery_archives_without_any_cloud_post(self):
        pending = self.pending_tag_rejection()
        count = len(self.api.posts)
        self.helper().recover(self.engine())
        self.assertFalse(pending.exists())
        self.assertEqual(len(self.api.posts), count)
        archived = next((Path(self.tmp.name) / 'rejected-server-tags').glob('*.json'))
        self.assertIn('tags', json.loads(archived.read_text())['payload'])

    def test_uncertain_or_unrelated_error_keeps_tag_request(self):
        pending = self.pending_tag_rejection()
        path = Path(self.tmp.name) / 'last-api-error.json'
        error = json.loads(path.read_text())
        error['http_status'] = 500
        path.write_text(json.dumps(error))
        with self.assertRaises(m.InfraError):
            self.helper().recover(self.engine())
        self.assertTrue(pending.exists())

    def test_old_tag_request_still_blocks_apply_until_recovered(self):
        self.pending_tag_rejection()
        count = len(self.api.posts)
        engine = self.engine()
        with self.assertRaisesRegex(m.InfraError, 'Unresolved server request'):
            engine.apply(engine.plan()['plan_sha256'])
        self.assertEqual(len(self.api.posts), count)


class RulePortRecoveryTests(unittest.TestCase):
    setUp = InfrastructureTests.setUp
    engine = InfrastructureTests.engine
    provision = InfrastructureTests.provision

    def helper(self):
        spec = importlib.util.spec_from_file_location('rule_recovery', Path(__file__).resolve().parents[1] / 'recover_rule.py')
        helper = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(helper)
        helper.infra = m
        return helper

    def pending_old_rule(self):
        self.provision()
        firewall = self.api.firewalls[0]
        firewall['rules'] = [r for r in firewall['rules'] if not (r['type'] == 'INGRESS' and r['srcDest'] == self.cfg['private_cidr'])]
        old = m.rule('INGRESS', 'ANY', self.cfg['private_cidr'])
        old.pop('portMin')
        old.pop('portMax')
        label = 'rule:' + firewall['name'] + ':' + m.digest(old)
        pending = self.engine().pending_path(label)
        pending.write_text(json.dumps(dict(operation=label, payload=old, phase='request_started')))
        error = dict(method='POST', path='/v3/firewalls/' + firewall['id'] + '/rules', http_status=422,
                     details={'errors': [dict(reason='VALIDATION_MIN', field=f, params={'required': ['0']})
                                         for f in ('portMin', 'portMax')]})
        (Path(self.tmp.name) / 'last-api-error.json').write_text(json.dumps(error))
        return pending

    def test_any_payload_has_explicit_zero_ports(self):
        row = m.rule('INGRESS', 'ANY', '10.20.30.0/24')
        self.assertEqual((row['portMin'], row['portMax']), (0, 0))
        self.assertEqual(m.rule('INGRESS', 'TCP', '51.81.168.118/32', 22)['portMin'], 22)

    def test_changed_payload_does_not_bypass_old_pending_digest(self):
        self.pending_old_rule()
        count = len(self.api.posts)
        engine = self.engine()
        with self.assertRaisesRegex(m.InfraError, 'Unresolved rule request'):
            engine.apply(engine.plan()['plan_sha256'])
        self.assertEqual(count, len(self.api.posts))

    def test_known_422_recovery_archives_only_and_then_allows_corrected_rule(self):
        pending = self.pending_old_rule()
        count = len(self.api.posts)
        self.helper().recover(self.engine())
        self.assertEqual(count, len(self.api.posts))
        self.assertFalse(pending.exists())
        self.assertEqual(len(list((Path(self.tmp.name) / 'rejected-http422').glob('*.json'))), 1)
        engine = self.engine()
        engine.apply(engine.plan()['plan_sha256'])
        body = self.api.posts[-1][1]
        self.assertEqual((body['portMin'], body['portMax']), (1, 65535))

    def test_unrelated_422_does_not_archive_or_submit(self):
        pending = self.pending_old_rule()
        path = Path(self.tmp.name) / 'last-api-error.json'
        error = json.loads(path.read_text())
        error['details']['errors'][0]['reason'] = 'OTHER_ERROR'
        path.write_text(json.dumps(error))
        count = len(self.api.posts)
        with self.assertRaises(m.InfraError):
            self.helper().recover(self.engine())
        self.assertTrue(pending.exists())
        self.assertEqual(count, len(self.api.posts))


class ImageSelectionTests(unittest.TestCase):
    def row(self):
        return dict(availabilityZone=m.ZONE, id=config()['image_id'], status='ACTIVE', osVersion='24.04')

    def test_exact_live_image_shape_is_accepted(self):
        row = self.row()
        self.assertEqual(m.select_image([row], row['id']), row)

    def test_equivalent_version_number_and_status_case_are_accepted(self):
        row = self.row()
        row.update(osVersion=24.04, status='active')
        self.assertEqual(m.select_image([row], row['id']), row)

    def test_inactive_or_different_os_has_specific_error(self):
        for field, value, message in [('status', 'DELETED', 'status'), ('osVersion', '22.04', 'osVersion')]:
            row = self.row()
            row[field] = value
            with self.assertRaisesRegex(m.InfraError, message):
                m.select_image([row], row['id'])

    def test_missing_id_is_not_silently_replaced(self):
        row = self.row()
        with self.assertRaisesRegex(m.InfraError, 'not found'):
            m.select_image([row], 'another-image-id')


class FirewallEncodingTests(unittest.TestCase):
    def test_transport_zero_range_readback_matches_full_range(self):
        for protocol in ('TCP', 'UDP'):
            actual = dict(type='INGRESS', version='IPV4', protocol=protocol,
                          srcDest='10.20.30.0/24', portStart=0, portEnd=0)
            desired = m.rule('INGRESS', protocol, '10.20.30.0/24', 1)
            desired['portMax'] = 65535
            self.assertEqual(m.rule_key(actual), m.rule_key(desired))

    def test_zero_range_never_matches_restricted_admin_ssh(self):
        actual = dict(type='INGRESS', version='IPV4', protocol='TCP',
                      srcDest='51.81.168.118/32', portStart=0, portEnd=0)
        self.assertNotEqual(m.rule_key(actual), m.rule_key(m.rule('INGRESS', 'TCP', '51.81.168.118/32', 22)))

    def test_protocol_zero_does_not_establish_any_transport(self):
        actual = dict(type='INGRESS', version='IPV4', protocol='0', srcDest='10.20.30.0/24', portStart=0, portEnd=0)
        self.assertNotEqual(m.rule_key(actual), m.rule_key(m.rule('INGRESS', 'ANY', '10.20.30.0/24')))
        self.assertEqual(m.rule_key(actual)[2], '0')
        actual['protocol'] = 0
        self.assertEqual(m.rule_key(actual)[2], '0')

    def test_numeric_tcp_udp_readback_keeps_ports_and_remote(self):
        for number, protocol, port in [('6', 'TCP', 22), ('17', 'UDP', 8472)]:
            actual = dict(type='INGRESS', version='IPV4', protocol=number, srcDest='10.20.30.0/24', portStart=port, portEnd=port)
            self.assertEqual(m.rule_key(actual), m.rule_key(m.rule('INGRESS', protocol, '10.20.30.0/24', port)))

    def test_legacy_any_pending_rule_does_not_skip_transport_verification(self):
        api = FakeAPI()
        with tempfile.TemporaryDirectory() as state:
            engine = m.Provisioner(api, config(), state)
            engine.apply(engine.plan()['plan_sha256'])
            payload = m.rule('INGRESS', 'ANY', config()['private_cidr'])
            label = 'rule:rahmati-devops-master:' + m.digest(payload)
            pending = engine.pending_path(label)
            pending.write_text(json.dumps(dict(operation=label, payload=payload, phase='response_received', id='synthetic-rule-id')))
            count = len(api.posts)
            engine = m.Provisioner(api, config(), state)
            with self.assertRaisesRegex(m.InfraError, 'Unresolved rule request'):
                engine.apply(engine.plan()['plan_sha256'])
            self.assertTrue(pending.exists())
            self.assertEqual(count, len(api.posts))

    def test_empty_provider_egress_fields_match_any_for_their_family(self):
        for version, remote in [('IPV4', '0.0.0.0/0'), ('IPV6', '::/0')]:
            row = dict(type='EGRESS', version=version, protocol='', srcDest='', portStart=0, portEnd=0)
            self.assertEqual(m.rule_key(row), ('EGRESS', version, 'ANY', remote, None, None))

    def test_blank_ipv4_egress_matches_desired_ipv4_egress(self):
        actual = dict(type='EGRESS', version='IPV4', protocol='', srcDest='', portStart=0, portEnd=0)
        self.assertEqual(m.rule_key(actual), m.rule_key(m.rule('EGRESS', 'ANY', '0.0.0.0/0')))

    def test_malformed_rule_address_has_specific_error(self):
        with self.assertRaisesRegex(m.InfraError, 'Unrecognized firewall'):
            m.rule_key(dict(type='EGRESS', version='IPV4', protocol='', srcDest='invalid'))

    def test_ipv6_baseline_does_not_admit_ipv6_ingress(self):
        api = FakeAPI()
        with tempfile.TemporaryDirectory() as state:
            e = m.Provisioner(api, config(), state)
            e.apply(e.plan()['plan_sha256'])
            api.firewalls[0]['rules'].append(dict(type='INGRESS', version='IPV6', protocol='', srcDest='', portStart=0, portEnd=0))
            with self.assertRaisesRegex(m.InfraError, 'unexpected rules'):
                m.Provisioner(api, config(), state).plan()


class PaginationTests(unittest.TestCase):
    def test_all_pages_and_total_validation(self):
        api = m.API('synthetic-not-a-secret')
        responses = [{'data': [{'id': i} for i in range(100)], 'meta': {'pagination': {'totalItems': 101}}},
                     {'data': [{'id': 100}], 'meta': {'pagination': {'totalItems': 101}}}]
        with patch.object(api, 'request', side_effect=responses) as request:
            self.assertEqual(len(api.listing('/flavors')), 101)
            self.assertEqual(request.call_count, 2)

    def test_incomplete_or_unknown_pagination_rejected(self):
        api = m.API('synthetic-not-a-secret')
        with patch.object(api, 'request', return_value={'data': [{}] * 100}):
            with self.assertRaises(m.InfraError):
                api.listing('/flavors')
        with patch.object(api, 'request', return_value={}):
            with self.assertRaises(m.InfraError):
                api.listing('/servers', legacy=True)


class TransportTests(unittest.TestCase):
    def test_transport_metadata_contains_stage_and_types_not_error_values(self):
        with tempfile.TemporaryDirectory() as state:
            api = m.API('SYNTHETIC_KEY', state)
            with patch.object(api.opener, 'open', side_effect=TimeoutError('PRIVATE_ERROR_VALUE')):
                with self.assertRaisesRegex(m.InfraError, 'connect'):
                    api.request('POST', m.V3 + '/servers', {})
            text = (Path(state) / 'last-transport-error.json').read_text()
            self.assertNotIn('SYNTHETIC_KEY', text)
            self.assertNotIn('PRIVATE_ERROR_VALUE', text)
            self.assertEqual(json.loads(text)['stage'], 'connect')
            self.assertEqual(json.loads(text)['exception_type'], 'TimeoutError')

    def test_http_validation_error_saved_without_credentials_or_resource_data(self):
        with tempfile.TemporaryDirectory() as state:
            api = m.API('SYNTHETIC_KEY', state)
            body = dict(message='Invalid dhcpRange; SYNTHETIC_KEY',
                        errors={'dhcpRange': 'required', 'api_key': 'SYNTHETIC_KEY'},
                        data={'password': 'PRIVATE_PASSWORD'})
            error = urllib.error.HTTPError(m.V3 + '/networks', 400, 'bad request', {},
                                           io.BytesIO(json.dumps(body).encode()))
            with patch.object(api.opener, 'open', side_effect=error):
                with self.assertRaisesRegex(m.InfraError, 'HTTP 400'):
                    api.request('POST', m.V3 + '/networks', {})
            saved = (Path(state) / 'last-api-error.json').read_text()
            self.assertNotIn('SYNTHETIC_KEY', saved)
            self.assertNotIn('PRIVATE_PASSWORD', saved)
            self.assertIn('dhcpRange', saved)
            self.assertEqual(json.loads(saved)['http_status'], 400)

    def test_post_timeout_does_not_retry_or_expose_error_values(self):
        api = m.API('SYNTHETIC_KEY')
        with patch.object(api.opener, 'open', side_effect=TimeoutError('SYNTHETIC_PRIVATE_DATA')) as request:
            with self.assertRaises(m.InfraError) as error:
                api.request('POST', m.V3 + '/servers', {'name': 'synthetic'})
            self.assertEqual(request.call_count, 1)
            self.assertNotIn('SYNTHETIC_PRIVATE_DATA', str(error.exception))
            self.assertNotIn('SYNTHETIC_KEY', str(error.exception))

    def test_other_destinations_and_redirects_are_rejected(self):
        api = m.API('SYNTHETIC_KEY')
        with patch.object(api.opener, 'open') as request:
            with self.assertRaises(m.InfraError):
                api.request('GET', 'https://example.com/servers')
            request.assert_not_called()
        self.assertIsNone(m.NoRedirect().redirect_request(None, None, 302, '', {}, 'https://example.com'))


class RecoveryTests(unittest.TestCase):
    setUp = InfrastructureTests.setUp
    engine = InfrastructureTests.engine

    def helper(self):
        spec = importlib.util.spec_from_file_location('recovery', Path(__file__).resolve().parents[1] / 'recover_network.py')
        helper = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(helper)
        # Use the already loaded engine module so errors and fake API have the same types.
        helper.infra = m
        return helper

    def test_recovery_creates_only_network_and_preserves_original_journal(self):
        self.api.fail_path = '/networks'
        engine = self.engine()
        with self.assertRaises(m.InfraError):
            engine.apply(engine.plan()['plan_sha256'])
        pending = next(Path(self.tmp.name).glob('pending-*.json'))
        old = json.loads(pending.read_text())
        old['payload'].pop('dhcpRange')
        pending.write_text(json.dumps(old))
        (Path(self.tmp.name) / 'last-api-error.json').write_text(json.dumps(dict(
            method='POST', path='/v3/networks', http_status=400,
            details={'errors': [{'reason': 'NET_ALLOCATION_POOL_REQUIRED'}]})))
        self.api.fail_path = None
        self.helper().recover(self.engine())
        self.assertEqual([p for p, b in self.api.posts], ['/networks', '/networks'])
        self.assertFalse(self.api.servers)
        self.assertFalse(self.api.firewalls)
        self.assertEqual(len(list((Path(self.tmp.name) / 'rejected-http400').glob('*.json'))), 1)
        self.assertNotIn('dhcpRange', json.loads(next((Path(self.tmp.name) / 'rejected-http400').glob('*.json')).read_text())['payload'])
        self.assertEqual(self.api.posts[-1][1]['dhcpRange'], '10.20.30.10,10.20.30.250')

    def test_recovery_requires_original_journal(self):
        with self.assertRaisesRegex(m.InfraError, 'original pending'):
            self.helper().recover(self.engine())
        self.assertFalse(self.api.posts)


if __name__ == '__main__':
    unittest.main()


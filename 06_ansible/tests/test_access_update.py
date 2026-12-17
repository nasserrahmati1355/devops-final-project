"""Existing-only firewall updates stay independent of VM offer catalogs."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from test_infrastructure import m, FakeAPI, config


class AccessUpdateTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.api=FakeAPI();self.cfg=config()
        engine=m.Provisioner(self.api,copy.deepcopy(self.cfg),self.tmp.name)
        engine.apply(engine.plan()['plan_sha256'])
        self.before=len(self.api.posts)
        self.cfg['admin_allowed_cidrs'].append('147.135.40.97/32')

    def engine(self): return m.AccessUpdater(self.api,copy.deepcopy(self.cfg),self.tmp.name)

    def test_retired_flavor_and_missing_offer_catalogs_do_not_block_three_rule_update(self):
        listing=self.api.listing
        def no_catalog(path,legacy=False):
            if path in ('/availability-zones','/flavors','/images'): raise AssertionError('Offer catalog must not be queried')
            return listing(path,legacy=legacy)
        self.api.price=999999999
        with patch.object(self.api,'listing',side_effect=no_catalog):
            engine=self.engine();plan=engine.plan()
            self.assertEqual(plan['plan']['scope'],'existing-admin-access-v1')
            self.assertIsNone(plan['plan']['daily_compute_irr'])
            self.assertEqual(len(plan['plan']['operations']),2)
            result=engine.apply(plan['plan_sha256'])
            self.assertTrue(result['changed'])
            self.assertNotIn('MUST_NOT_BE_RETURNED',json.dumps(result))
            delta=self.api.posts[self.before:]
            self.assertEqual(len(delta),3)
            self.assertTrue(all(path.endswith('/rules') for path,body in delta))
            self.assertTrue(all(body['remoteIp']=='147.135.40.97/32' for path,body in delta))
            self.assertEqual(sorted(body['portMin'] for path,body in delta),[22,22,6443])
            count=len(self.api.posts);engine=self.engine();plan=engine.plan()
            self.assertFalse(plan['needs_changes']);engine.apply(plan['plan_sha256'])
            self.assertEqual(len(self.api.posts),count)

    def test_access_scope_hash_differs_from_full_provisioning_scope(self):
        full=m.Provisioner(self.api,copy.deepcopy(self.cfg),self.tmp.name).plan()
        with self.assertRaises(m.InfraError): self.engine().apply(full['plan_sha256'])
        self.assertEqual(len(self.api.posts),self.before)

    def test_exact_rule_changes_invalidate_hash_even_when_operation_counts_match(self):
        planned=self.engine().plan()
        firewall=self.api.firewalls[0]
        firewall['rules']=[r for r in firewall['rules'] if not (r.get('srcDest')=='51.81.168.118/32' and r.get('portStart')==22)]
        firewall['rules'].append(m.rule('INGRESS','TCP','147.135.40.97/32',22))
        changed=self.engine().plan()
        self.assertEqual(planned['plan']['operations'],changed['plan']['operations'])
        self.assertNotEqual(planned['plan_sha256'],changed['plan_sha256'])
        with self.assertRaises(m.InfraError): self.engine().apply(planned['plan_sha256'])
        self.assertEqual(len(self.api.posts),self.before)

    def test_missing_existing_resources_fail_without_creating_replacements(self):
        for name in ('networks','firewalls','servers'):
            old=copy.deepcopy(getattr(self.api,name));setattr(self.api,name,[])
            try:
                with self.assertRaises(m.InfraError): self.engine().plan()
                self.assertEqual(len(self.api.posts),self.before)
            finally: setattr(self.api,name,old)

    def test_missing_private_baseline_rule_is_not_repaired_by_access_mode(self):
        rules=self.api.firewalls[0]['rules']
        rules[:]=[r for r in rules if not (r.get('srcDest')==self.cfg['private_cidr'] and r.get('protocol')=='6')]
        with self.assertRaisesRegex(m.InfraError,'non-admin'): self.engine().plan()
        self.assertEqual(len(self.api.posts),self.before)

    def test_independent_mutation_guard_rejects_other_paths_or_payloads(self):
        engine=self.engine();engine.plan()
        for path in ('/servers','/networks','/firewalls','/firewalls/unrelated/rules'):
            with self.assertRaises(m.InfraError): engine.create('anything',path,{})
        body=m.rule('INGRESS','TCP','147.135.40.97/32',22)
        body['unexpected']='not part of approved payload'
        label='rule:'+engine.firewalls['master']['name']+':'+m.digest(body)
        with self.assertRaises(m.InfraError): engine.create(label,'/firewalls/'+self.api.firewalls[0]['id']+'/rules',body)
        self.assertEqual(len(self.api.posts),self.before)

    def test_unknown_post_outcome_is_journaled_and_not_replayed(self):
        self.api.fail_path='/firewalls/'+self.api.firewalls[0]['id']+'/rules'
        engine=self.engine();plan=engine.plan()
        with self.assertRaises(m.InfraError): engine.apply(plan['plan_sha256'])
        self.assertEqual(len(self.api.posts),self.before+1)
        engine=self.engine();plan=engine.plan()
        with self.assertRaisesRegex(m.InfraError,'journal'): engine.apply(plan['plan_sha256'])
        self.assertEqual(len(self.api.posts),self.before+1)
        self.assertEqual(len(list(Path(self.tmp.name).glob('pending-*.json'))),1)

    def test_verified_accepted_access_receipt_is_reconciled_without_duplicate_post(self):
        request=self.api.request;failed=False
        def fail_readback(method,url,body=None):
            nonlocal failed
            if method=='GET' and len(self.api.posts)>self.before and not failed:
                failed=True;raise m.InfraError('temporary GET failure after accepted POST')
            return request(method,url,body)
        with patch.object(self.api,'request',side_effect=fail_readback):
            engine=self.engine();plan=engine.plan()
            with self.assertRaises(m.InfraError): engine.apply(plan['plan_sha256'])
        self.assertEqual(len(self.api.posts),self.before+1)
        engine=self.engine();plan=engine.plan();engine.apply(plan['plan_sha256'])
        self.assertEqual(len(self.api.posts),self.before+3)
        self.assertFalse(list(Path(self.tmp.name).glob('pending-*.json')))

    def test_wrong_binding_or_foreign_network_still_blocks_access_update(self):
        self.api.servers[0]['security_groups'][0]['id']='foreign-firewall'
        with self.assertRaises(m.InfraError): self.engine().plan()
        self.assertEqual(len(self.api.posts),self.before)


if __name__=='__main__': unittest.main()

"""Check the real HTTP contract, authorization, metrics and bounded state."""
from concurrent.futures import ThreadPoolExecutor
import unittest
from uuid import uuid4

from fastapi.testclient import TestClient
from app import __version__
from app.config import Settings
from app.main import create_app

TOKEN = "test-only-token-for-unit-tests-12345"
AUTH = {"X-API-Key": TOKEN}


class APITests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(create_app(Settings(environment="test", api_token=TOKEN)))
        self.addCleanup(self.client.close)

    def test_health_readiness_and_configuration(self):
        self.assertEqual(self.client.get('/health').json(), {'status':'ok', 'version':__version__})
        self.assertEqual(self.client.get('/readyz').json(), {'status':'ready'})
        info = self.client.get('/info').json()
        self.assertEqual(info['environment'], 'test')
        self.assertTrue(info['writes_enabled'])
        self.assertNotIn(TOKEN, str(info))
        self.assertNotIn(TOKEN, repr(Settings(api_token=TOKEN)))

    def test_task_lifecycle_and_pending_metrics(self):
        response = self.client.post('/tasks', json={'title':'  Prepare presentation  '}, headers=AUTH)
        self.assertEqual(response.status_code, 201)
        task = response.json()
        self.assertEqual(task['title'], 'Prepare presentation')
        self.assertFalse(task['completed'])
        url = '/tasks/' + task['id']
        self.assertEqual(self.client.get(url).json(), task)
        self.assertEqual(self.client.get('/tasks').json()['count'], 1)
        self.assertIn('rahmati_tasks{state="pending"} 1.0', self.client.get('/metrics').text)
        self.assertTrue(self.client.patch(url, json={'completed':True}, headers=AUTH).json()['completed'])
        self.assertIn('rahmati_tasks{state="pending"} 0.0', self.client.get('/metrics').text)
        self.assertEqual(self.client.delete(url, headers=AUTH).status_code, 204)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.get('/tasks').json(), {'items':[], 'count':0})

    def test_all_writes_require_valid_key_and_rejections_do_not_change_state(self):
        task_id = self.client.post('/tasks', json={'title':'Keep this task'}, headers=AUTH).json()['id']
        for headers in ({}, {'X-API-Key':'incorrect'}):
            for method,url,body in [('post','/tasks',{'title':'Reject'}), ('patch','/tasks/'+task_id,{'completed':True}), ('delete','/tasks/'+task_id,None)]:
                with self.subTest(method=method,headers=headers):
                    kwargs = {'headers':headers}
                    if body is not None: kwargs['json'] = body
                    self.assertEqual(getattr(self.client,method)(url, **kwargs).status_code, 401)
        self.assertEqual(self.client.get('/tasks').json()['count'], 1)
        self.assertFalse(self.client.get('/tasks/'+task_id).json()['completed'])

    def test_no_configured_key_disables_writes(self):
        with TestClient(create_app(Settings())) as client:
            self.assertEqual(client.get('/health').status_code, 200)
            self.assertEqual(client.post('/tasks', json={'title':'Blocked'}, headers=AUTH).status_code, 503)
            self.assertEqual(client.get('/tasks').json()['count'], 0)

    def test_validation_and_missing_resources(self):
        for body in ({'title':''}, {'title':'  '}, {'title':'x'*161}, {'title':'Task','unknown':True}):
            self.assertEqual(self.client.post('/tasks', json=body, headers=AUTH).status_code, 422)
        missing = '/tasks/' + str(uuid4())
        self.assertEqual(self.client.get(missing).status_code, 404)
        self.assertEqual(self.client.patch(missing, json={'completed':True}, headers=AUTH).status_code, 404)
        self.assertEqual(self.client.delete(missing, headers=AUTH).status_code, 404)
        self.assertEqual(self.client.patch(missing, json={'completed':'yes'}, headers=AUTH).status_code, 422)

    def test_capacity_is_bounded_and_delete_frees_capacity(self):
        with TestClient(create_app(Settings(api_token=TOKEN, max_tasks=1))) as client:
            task = client.post('/tasks', json={'title':'First'}, headers=AUTH).json()
            self.assertEqual(client.post('/tasks', json={'title':'Second'}, headers=AUTH).status_code, 409)
            self.assertEqual(client.delete('/tasks/'+task['id'], headers=AUTH).status_code, 204)
            self.assertEqual(client.post('/tasks', json={'title':'Replacement'}, headers=AUTH).status_code, 201)

    def test_concurrent_creates_have_unique_ids_and_consistent_count(self):
        def create(i):
            response = self.client.post('/tasks', json={'title':'Task '+str(i)}, headers=AUTH)
            self.assertEqual(response.status_code, 201)
            return response.json()['id']
        with ThreadPoolExecutor(max_workers=8) as pool:
            ids = list(pool.map(create, range(24)))
        self.assertEqual(len(set(ids)), 24)
        self.assertEqual(self.client.get('/tasks').json()['count'], 24)

    def test_metric_labels_use_route_templates_and_do_not_include_secrets(self):
        for _ in range(5): self.client.get('/tasks/'+str(uuid4()))
        self.client.get('/random-secret-looking-path')
        self.client.post('/tasks', json={'title':'confidential-title'}, headers=AUTH)
        metrics = self.client.get('/metrics').text
        self.assertIn('route="/tasks/{task_id}"', metrics)
        self.assertIn('route="__unmatched__"', metrics)
        for secret in (TOKEN, 'random-secret-looking-path', 'confidential-title'):
            self.assertNotIn(secret, metrics)

    def test_new_process_state_is_empty_and_config_is_validated(self):
        self.client.post('/tasks', json={'title':'Ephemeral'}, headers=AUTH)
        with TestClient(create_app(Settings(api_token=TOKEN))) as fresh:
            self.assertEqual(fresh.get('/tasks').json()['count'], 0)
        for kwargs in ({'environment':'invalid'}, {'environment':'prod'}, {'api_token':'short'}, {'max_tasks':0}, {'max_tasks':True}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError): Settings(**kwargs)


if __name__ == '__main__': unittest.main()

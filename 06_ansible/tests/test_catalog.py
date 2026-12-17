"""Regression checks for actual YAML expressions; no credentials or network used.
Run with the Python interpreter inside the Ansible pipx environment.
"""
import unittest
from pathlib import Path
import yaml
from jinja2 import Environment

TASKS = yaml.safe_load((Path(__file__).resolve().parents[1] / 'tasks/read_catalog.yml').read_text(encoding='utf-8-sig'))
ENV = Environment()

class CatalogSchemaTests(unittest.TestCase):
    def valid(self, response):
        task = next(t for t in TASKS if t['name'] == 'Validate catalog response')
        return all(ENV.compile_expression(expr)(catalog_first={'json': response}) for expr in task['ansible.builtin.assert']['that'])

    def test_null_is_empty(self):
        self.assertTrue(self.valid({'data': None}))
        task = next(t for t in TASKS if t['name'] == 'Calculate pagination')
        expr = task['ansible.builtin.set_fact']['catalog_items'].strip()[2:-2].strip()
        self.assertEqual(ENV.compile_expression(expr)(catalog_first={'json': {'data': None}}), [])

    def test_lists_are_accepted(self):
        for value in [[], [{'id': 'synthetic'}]]:
            self.assertTrue(self.valid({'data': value}))

    def test_unexpected_shapes_rejected(self):
        for response in [{}, [], {'data': {}}, {'data': ''}, {'data': False}, {'data': 3}]:
            with self.subTest(response=response):
                self.assertFalse(self.valid(response))

    def test_null_cannot_hide_nonzero_total(self):
        task = next(t for t in TASKS if t['name'] == 'Check completeness against advertised total')
        expr = task['ansible.builtin.assert']['that'][0]
        fn = ENV.compile_expression(expr)
        self.assertFalse(fn(catalog_pagination={'totalItems': 1}, catalog_items=[]))
        self.assertTrue(fn(catalog_pagination={'totalItems': 0}, catalog_items=[]))



# Route selection regression checks against the actual YAML URL expression.
class CatalogRouteTests(unittest.TestCase):
    def test_server_uses_v1_zone_without_pagination(self):
        task = next(t for t in TASKS if t['name'] == 'Read first catalog page')
        expr = task['ansible.builtin.uri']['url'][2:-2].strip()
        fn = ENV.compile_expression(expr)
        context = dict(arvan_availability_zone='ir-thr-ba1', arvan_api_base='https://ecc.ir-central1.arvanapis.ir/v3', arvan_page_size=100)
        self.assertEqual(fn(catalog_endpoint='servers', **context), 'https://napi.arvancloud.ir/ecc/v1/regions/ir-thr-ba1/servers')
        for endpoint in ['availability-zones', 'flavors', 'images', 'networks', 'firewalls']:
            self.assertEqual(fn(catalog_endpoint=endpoint, **context), context['arvan_api_base'] + '/' + endpoint + '?page=1&perPage=100')

if __name__ == '__main__':
    unittest.main()


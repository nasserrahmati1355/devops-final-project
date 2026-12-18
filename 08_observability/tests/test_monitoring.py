import base64
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
import urllib.error
from unittest.mock import Mock, patch

import yaml

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parent
CHART = ROOT / "charts/rahmati-observability"
HELM = os.environ.get("HELM_TEST_BINARY", str(PROJECT / "09_kubernetes/.tools/helm/helm"))
PROMTOOL = os.environ.get("PROMTOOL_TEST_BINARY")


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


monitor = load("monitor_unit", ROOT / "monitor_cluster.py")
alerts = load("alerts_unit", ROOT / "test_alerts.py")


def render():
    result = subprocess.run([HELM, "template", "rahmati-observability", str(CHART), "-n", monitor.NAMESPACE],
                            text=True, capture_output=True, check=True)
    return {(r["kind"], r["metadata"]["name"]): r for r in yaml.safe_load_all(result.stdout) if r}


class ChartTests(unittest.TestCase):
    def test_budget_images_probes_and_secret_reference(self):
        rows = render()
        lock = json.loads((ROOT / "image-lock.json").read_text())
        total = 0
        for image in lock["images"]:
            spec = rows[("Deployment", image["name"])]["spec"]
            pod = spec["template"]["spec"]
            container = pod["containers"][0]
            self.assertEqual(container["image"], image["repository"] + "@" + image["digest"])
            self.assertEqual(spec["replicas"], 1)
            self.assertFalse(pod["automountServiceAccountToken"])
            self.assertTrue(pod["securityContext"]["runAsNonRoot"])
            self.assertEqual(pod["nodeSelector"]["kubernetes.io/hostname"], "rahmatik8sworker01")
            self.assertTrue(container["securityContext"]["readOnlyRootFilesystem"])
            self.assertIn("httpGet", container["readinessProbe"])
            total += int(container["resources"]["limits"]["memory"].removesuffix("Mi"))
            self.assertEqual(rows[("Service", image["name"])]["spec"]["type"], "ClusterIP")
        self.assertEqual(total, 768)
        env = rows[("Deployment", "grafana")]["spec"]["template"]["spec"]["containers"][0]["env"]
        credential = next(e for e in env if e["name"] == "GF_SECURITY_ADMIN_PASSWORD")
        self.assertNotIn("value", credential)
        self.assertEqual(credential["valueFrom"]["secretKeyRef"]["name"], "grafana-admin")

    def test_provisioned_dashboard_and_two_environment_scrapes(self):
        data = render()[("ConfigMap", "rahmati-monitoring-config")]["data"]
        config = yaml.safe_load(data["prometheus.yml"])
        targets = config["scrape_configs"][0]["static_configs"]
        self.assertEqual({t["labels"]["environment"] for t in targets}, {"dev", "prod"})
        rules = yaml.safe_load(data["alerts.yml"])["groups"][0]["rules"]
        self.assertEqual({r["alert"] for r in rules}, {"TaskApiDown", "TaskBacklogHigh"})
        self.assertTrue(all(r["for"] == "30s" for r in rules))
        self.assertIn("{{ $labels.environment }}", data["alerts.yml"])
        dashboard = json.loads(data["dashboard.json"])
        self.assertEqual(dashboard["uid"], "rahmati-task-api")
        self.assertEqual(len(dashboard["panels"]), 5)
        self.assertTrue(all(p["datasource"]["uid"] == "rahmati-prometheus" for p in dashboard["panels"]))
        ingress = render()[("Ingress", "grafana")]["spec"]
        self.assertEqual(ingress["rules"][0]["http"]["paths"][0]["path"], "/grafana")
        self.assertEqual(ingress["tls"][0]["secretName"], "rahmati-task-api-tls")

    def test_wrong_scope_and_unpinned_images_are_rejected(self):
        for extra in (("-n", "default"), ("--set", "grafanaImage=grafana:latest"), ("--set", "adminPassword=do-not-use-values")):
            result = subprocess.run([HELM, "template", "rahmati-observability", str(CHART), "-n", monitor.NAMESPACE, *extra],
                                    text=True, capture_output=True)
            self.assertNotEqual(result.returncode, 0)


@unittest.skipUnless(PROMTOOL, "Set PROMTOOL_TEST_BINARY for real Prometheus validation")
class PromtoolTests(unittest.TestCase):
    def test_real_config_and_alert_firing_and_resolution(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = yaml.safe_load((CHART / "files/prometheus.yml").read_text())
            config["rule_files"] = [str(CHART / "files/alerts.yml")]
            path = root / "prometheus.yml"
            path.write_text(yaml.safe_dump(config))
            result = subprocess.run([PROMTOOL, "check", "config", str(path)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            test = yaml.safe_load((ROOT / "tests/alerts.test.yml").read_text())
            test["rule_files"] = [str(CHART / "files/alerts.yml")]
            path = root / "alerts.test.yml"
            path.write_text(yaml.safe_dump(test))
            result = subprocess.run([PROMTOOL, "test", "rules", str(path)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


class VerificationTests(unittest.TestCase):
    def test_credentials_require_ownership_and_valid_data(self):
        secret = {"type": "Opaque", "immutable": True, "metadata": {"name": "grafana-admin", "namespace": monitor.NAMESPACE,
            "labels": {"app.kubernetes.io/part-of": monitor.PROJECT, "app.kubernetes.io/managed-by": "Ansible"}},
            "data": {"admin-password": base64.b64encode(b"a" * 48).decode()}}
        self.assertTrue(monitor.secret_valid(secret))
        secret["metadata"]["namespace"] = "foreign"
        self.assertFalse(monitor.secret_valid(secret))
        secret["metadata"]["namespace"] = monitor.NAMESPACE
        secret["data"]["admin-password"] = "invalid"
        self.assertFalse(monitor.secret_valid(secret))

    def test_foreign_resources_stop_before_install(self):
        api = Mock()
        api.get.return_value = {"metadata": {"labels": {"app.kubernetes.io/part-of": monitor.PROJECT}}}
        api.owned.return_value = False
        with patch.object(monitor, "api_module", return_value=api), patch.dict(os.environ):
            with self.assertRaisesRegex(ValueError, "Foreign"):
                monitor.manage("install", 1200)
        api.run.assert_not_called()
        api.kube.assert_not_called()

    def test_alert_polling_requires_the_dev_alert_and_firing_state(self):
        rows = [
            {"data": {"alerts": [{"labels": {"alertname": "TaskApiDown", "environment": "prod"}, "state": "firing"}]}},
            {"data": {"alerts": [{"labels": {"alertname": "TaskApiDown", "environment": "dev"}, "state": "pending"}]}},
            {"data": {"alerts": [{"labels": {"alertname": "TaskApiDown", "environment": "dev"}, "state": "firing"}]}}
        ]
        with patch.object(alerts.monitor, "request", side_effect=rows) as request, patch.object(alerts.time, "sleep"), patch.object(alerts, "EVENTS", []):
            alerts.wait_alert("http://fixture", "TaskApiDown", True)
            self.assertEqual(request.call_count, 3)
            self.assertEqual(alerts.EVENTS[0]["state"], "firing")

    def test_probe_cleanup_and_dev_replica_restore_even_when_alert_wait_fails(self):
        for failure_name in ("TaskBacklogHigh", "TaskApiDown"):
            api = Mock()
            deployment = {"metadata": {"labels": {"app.kubernetes.io/part-of": monitor.PROJECT}, "annotations": {
                "meta.helm.sh/release-name": "rahmati-task-api", "meta.helm.sh/release-namespace": "rahmati-app-dev"}},
                "spec": {"replicas": 1}, "status": {"readyReplicas": 1}}
            api.kube.return_value = json.dumps(deployment)
            api.get.return_value = {"spec": {"clusterIP": "10.1.2.3"}}
            def probe(api, mode, ids=None):
                return {"ids": ["fixture-id"]} if mode == "create" else {"count": 0}
            def wait(prom, name, firing):
                if name == failure_name and firing: raise ValueError("injected timeout")
            with patch.object(alerts.monitor, "api_module", return_value=api), patch.object(alerts.monitor, "verify"), \
                    patch.object(alerts, "dev_probe", side_effect=probe) as dev_probe, patch.object(alerts, "wait_alert", side_effect=wait):
                with self.assertRaisesRegex(ValueError, "injected"):
                    alerts.test()
                self.assertTrue(any(c.args[1:] == ("delete", ["fixture-id"]) for c in dev_probe.call_args_list))
                scales = [c.args for c in api.kube.call_args_list if c.args and c.args[0] == "scale"]
                self.assertTrue(all(c[3] == "rahmati-app-dev" for c in scales))
                if failure_name == "TaskApiDown":
                    self.assertIn(("scale", "deployment/task-api", "-n", "rahmati-app-dev", "--replicas=1"), scales)


class ReadRecoveryTests(unittest.TestCase):
    def test_transient_timeout_retries_the_same_get_without_logging_credentials(self):
        response = io.StringIO('{"database": "ok"}')
        with patch.object(monitor.urllib.request, "urlopen", side_effect=[TimeoutError("private-dummy"), response]) as opener, \
                patch.object(monitor.time, "sleep") as sleep, patch.object(monitor, "READ_RETRIES", 0):
            result = monitor.request("http://10.1.2.3:3000", "/grafana/api/health", password="private-dummy")
            self.assertEqual(result, {"database": "ok"})
            self.assertEqual(opener.call_count, 2)
            self.assertEqual(monitor.READ_RETRIES, 1)
            self.assertTrue(all(c.args[0].get_method() == "GET" for c in opener.call_args_list))
            self.assertTrue(all(c.kwargs["timeout"] == 20 for c in opener.call_args_list))
            sleep.assert_called_once_with(2)

    def test_persistent_timeout_reports_endpoint_without_secret_or_query(self):
        with patch.object(monitor.urllib.request, "urlopen", side_effect=TimeoutError("private-dummy")) as opener, patch.object(monitor.time, "sleep"):
            with self.assertRaises(monitor.APIReadError) as caught:
                monitor.request("http://10.1.2.3:3000", "/grafana/api/health?private-dummy", "private-dummy")
            self.assertEqual(opener.call_count, 3)
            self.assertTrue(caught.exception.retryable)
            self.assertIn("GET http://10.1.2.3:3000/grafana/api/health", str(caught.exception))
            self.assertNotIn("private-dummy", str(caught.exception))

    def test_unauthorized_response_is_not_retried_or_echoed(self):
        error = urllib.error.HTTPError("http://fixture/health", 401, "private-dummy", {}, io.BytesIO(b"private-dummy"))
        with patch.object(monitor.urllib.request, "urlopen", side_effect=error) as opener, patch.object(monitor.time, "sleep") as sleep:
            with self.assertRaises(monitor.APIReadError) as caught:
                monitor.request("http://fixture", "/health", "private-dummy")
            self.assertFalse(caught.exception.retryable)
            self.assertEqual(opener.call_count, 1)
            self.assertIn("HTTP 401", str(caught.exception))
            self.assertNotIn("private-dummy", str(caught.exception))
            sleep.assert_not_called()

    def test_readiness_recovers_but_respects_deadline_and_authentication_failure(self):
        with patch.object(monitor, "verify", side_effect=[ValueError("warming"), {"ok": True}]) as verify, \
                patch.object(monitor.time, "monotonic", side_effect=[0, 1]), patch.object(monitor.time, "sleep"):
            self.assertEqual(monitor.verify_ready(None), {"ok": True})
            self.assertEqual(verify.call_count, 2)
        for error in (monitor.APIReadError("GET endpoint timed out", True), monitor.APIReadError("HTTP 401", False)):
            with patch.object(monitor, "verify", side_effect=error) as verify, \
                    patch.object(monitor.time, "monotonic", side_effect=[0, 121]), patch.object(monitor.time, "sleep") as sleep:
                with self.assertRaises(monitor.APIReadError):
                    monitor.verify_ready(None)
                self.assertEqual(verify.call_count, 1)
                sleep.assert_not_called()

    def test_four_events_and_cleanup_receipt_survive_final_health_failure(self):
        api = Mock()
        api.kube.return_value = json.dumps({"metadata": {"labels": {"app.kubernetes.io/part-of": monitor.PROJECT},
            "annotations": {"meta.helm.sh/release-name": "rahmati-task-api", "meta.helm.sh/release-namespace": "rahmati-app-dev"}},
            "spec": {"replicas": 1}, "status": {"readyReplicas": 1}})
        api.get.return_value = {"spec": {"clusterIP": "10.1.2.3"}}
        def probe(api, mode, ids=None):
            return {"ids": ["fixture-id"]} if mode == "create" else {"count": 0}
        def wait(prom, name, firing):
            alerts.event(name, "firing" if firing else "resolved")
        with tempfile.TemporaryDirectory() as directory:
            receipt = Path(directory) / "receipt.json"
            with patch.object(alerts.monitor, "api_module", return_value=api), \
                    patch.object(alerts.monitor, "verify", side_effect=[None, monitor.APIReadError("GET /api/health timeout", True)]), \
                    patch.object(alerts, "dev_probe", side_effect=probe), patch.object(alerts, "wait_alert", side_effect=wait), \
                    patch.object(alerts, "EVENTS", []), patch.object(alerts, "RECEIPT_PATH", receipt), \
                    patch.object(alerts, "CLEANUP", {}):
                with self.assertRaises(monitor.APIReadError):
                    alerts.test()
                saved = json.loads(receipt.read_text())
                self.assertEqual(saved["phase"], "final_checks")
                self.assertEqual(len(saved["events"]), 4)
                self.assertEqual(saved["cleanup"], {"probe_tasks_removed": True, "dev_replica_restored": True})
                alerts.save_receipt("failed")
                self.assertEqual(json.loads(receipt.read_text())["status"], "failed")


if __name__ == "__main__":
    unittest.main()

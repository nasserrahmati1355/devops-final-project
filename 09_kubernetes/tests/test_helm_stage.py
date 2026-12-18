import base64
import contextlib
import copy
import gzip
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import importlib.util
import io
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
import urllib.request
from urllib.parse import urlsplit

import yaml
from jinja2 import Environment

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parent
CHART = ROOT / "charts" / "task-api"
HELM = os.environ.get("HELM_TEST_BINARY", str(ROOT / ".tools" / "helm" / "helm"))


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


guard = module("app_guard", PROJECT / "06_ansible" / "filter_plugins" / "app_release.py")
installer = module("helm_installer", ROOT / "helm.py")
verifier = module("release_verifier", ROOT / "verify_release.py")


def render(environment="dev", extra=()):
    command = [HELM, "template", "rahmati-task-api", str(CHART), "--namespace", "rahmati-app-" + environment,
               "--values", str(CHART / ("values-" + environment + ".yaml")), *extra]
    result = subprocess.run(command, capture_output=True, text=True, check=True)
    return {r["kind"]: r for r in yaml.safe_load_all(result.stdout) if r}


class HelmRenderTests(unittest.TestCase):
    def test_both_environment_values_and_real_helm_lint(self):
        for environment, limit in (("dev", "100"), ("prod", "200")):
            with self.subTest(environment=environment):
                subprocess.run([HELM, "lint", str(CHART), "--strict", "--values", str(CHART / ("values-" + environment + ".yaml"))], capture_output=True, check=True)
                rows = render(environment)
                self.assertEqual(set(rows), {"Deployment", "ConfigMap", "Service"})
                self.assertEqual(rows["ConfigMap"]["data"]["APP_ENV"], environment)
                self.assertEqual(rows["ConfigMap"]["data"]["APP_MAX_TASKS"], limit)
                self.assertEqual(rows["Service"]["spec"]["type"], "ClusterIP")

    def test_digest_security_budget_and_http_probes(self):
        rows = render()
        dep = rows["Deployment"]["spec"]
        pod = dep["template"]["spec"]
        container = pod["containers"][0]
        lock = json.loads((PROJECT / "04_application" / "published-image-lock.json").read_text())
        self.assertEqual(container["image"], lock["repository"] + "@" + lock["digest"])
        self.assertEqual(dep["replicas"], 1)
        self.assertEqual(dep["strategy"]["type"], "Recreate")
        self.assertEqual(pod["nodeSelector"]["kubernetes.io/hostname"], "rahmatik8sworker01")
        self.assertIs(pod["automountServiceAccountToken"], False)
        self.assertEqual(pod["securityContext"]["runAsUser"], 10001)
        self.assertIs(container["securityContext"]["readOnlyRootFilesystem"], True)
        self.assertEqual(container["securityContext"]["capabilities"]["drop"], ["ALL"])
        self.assertEqual(container["resources"]["limits"]["memory"], "128Mi")
        for key, path in (("startupProbe", "/health"), ("readinessProbe", "/readyz"), ("livenessProbe", "/health")):
            self.assertEqual(container[key]["httpGet"], {"path": path, "port": "http"})
        self.assertNotIn("APP_API_TOKEN", rows["ConfigMap"]["data"])
        self.assertEqual(container["env"][0]["valueFrom"]["secretKeyRef"], {"name": "task-api-credentials", "key": "APP_API_TOKEN"})

    def test_demo_upgrade_changes_config_checksum_without_changing_image(self):
        before = render()
        after = render(extra=("--values", str(CHART / "values-demo.yaml")))
        a = before["Deployment"]["spec"]["template"]
        b = after["Deployment"]["spec"]["template"]
        self.assertNotEqual(a["metadata"]["annotations"]["checksum/config"], b["metadata"]["annotations"]["checksum/config"])
        self.assertEqual(a["spec"]["containers"][0]["image"], b["spec"]["containers"][0]["image"])
        self.assertEqual(after["ConfigMap"]["data"]["APP_MESSAGE"], "Rahmati task API - upgrade demonstration")

    def test_ingress_ip_style_and_dns_style_render(self):
        for host in ("", "api.example.test"):
            ingress = render(extra=("--set", "ingress.enabled=true", "--set-string", "ingress.host=" + host))["Ingress"]["spec"]
            self.assertEqual(ingress["tls"][0]["secretName"], "rahmati-task-api-tls")
            self.assertEqual(ingress["rules"][0].get("host", ""), host)
            self.assertEqual(ingress["rules"][0]["http"]["paths"][0]["backend"]["service"]["port"]["name"], "http")

    def test_unsafe_or_invalid_values_are_rejected(self):
        for setting in ("replicaCount=2", "app.maxTasks=0", "app.environment=invalid", "image.digest=latest", "auth.token=do-not-store-secrets-in-values", "workerHostname=foreign-host"):
            with self.subTest(setting=setting):
                result = subprocess.run([HELM, "template", "rahmati-task-api", str(CHART), "--set", setting], capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("schema", result.stderr.lower())


class HelmListCompatibilityTests(unittest.TestCase):
    def test_all_playbook_helm_commands_use_flags_supported_by_the_pinned_binary(self):
        play = yaml.safe_load((PROJECT / "06_ansible" / "deploy_app.yml").read_text())[0]
        env = Environment()
        count = 0
        for task in play["tasks"]:
            arguments = task.get("ansible.builtin.command", {}).get("argv", [])
            if not arguments or arguments[0] != "{{ app_helm }}":
                continue
            with self.subTest(task=task["name"]):
                command = [env.from_string(arg).render(app_helm=HELM, app_namespace="rahmati-app-dev",
                    app_release="rahmati-task-api", app_root="unused-local-fixture", app_environment="dev", app_rollback_revision=1)
                    for arg in arguments]
                result = subprocess.run([*command, "--help"], capture_output=True, text=True, timeout=15)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertNotIn("unknown flag", result.stderr)
                count += 1
        self.assertGreaterEqual(count, 7)

    def test_actual_playbook_list_command_reads_existing_releases_in_all_states(self):
        play = yaml.safe_load((PROJECT / "06_ansible" / "deploy_app.yml").read_text())[0]
        task = next(t for t in play["tasks"] if t["name"] == "Read Helm releases in the existing namespace")
        env = Environment()
        argv = [env.from_string(arg).render(app_helm=HELM, app_namespace="rahmati-app-dev")
                for arg in task["ansible.builtin.command"]["argv"]]
        state = {"status": "deployed", "requests": []}

        def secret(name):
            release = {"name": name, "namespace": "rahmati-app-dev", "version": 1,
                "info": {"status": state["status"], "description": "Local fixture",
                    "first_deployed": "2026-12-17T10:00:00Z", "last_deployed": "2026-12-17T10:00:00Z"},
                "chart": {"metadata": {"name": "task-api", "version": "0.10.0", "appVersion": "0.8.0"}}, "manifest": ""}
            inner = base64.b64encode(gzip.compress(json.dumps(release).encode()))
            return {"apiVersion": "v1", "kind": "Secret", "type": "helm.sh/release.v1",
                "metadata": {"name": "sh.helm.release.v1." + name + ".v1", "namespace": "rahmati-app-dev",
                    "labels": {"owner": "helm", "name": name, "status": state["status"], "version": "1"}},
                "data": {"release": base64.b64encode(inner).decode()}}

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_GET(self):
                path = urlsplit(self.path).path
                state["requests"].append(path)
                if path == "/version":
                    data = {"major": "1", "minor": "37", "gitVersion": "v1.37.4"}
                elif path == "/api/v1/namespaces/rahmati-app-dev/secrets":
                    data = {"apiVersion": "v1", "kind": "SecretList", "metadata": {},
                            "items": [secret("rahmati-task-api"), secret("another-release")]}
                else:
                    self.send_error(404)
                    return
                body = json.dumps(data).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server, tempfile.TemporaryDirectory() as directory:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                config = Path(directory) / "kubeconfig"
                config.write_text(yaml.safe_dump({"apiVersion": "v1", "kind": "Config",
                    "clusters": [{"name": "local", "cluster": {"server": "http://127.0.0.1:" + str(server.server_port)}}],
                    "contexts": [{"name": "local", "context": {"cluster": "local", "namespace": "rahmati-app-dev", "user": "local"}}],
                    "users": [{"name": "local", "user": {}}], "current-context": "local"}))
                for status in ("deployed", "failed", "pending-upgrade"):
                    with self.subTest(status=status):
                        state["status"] = status
                        result = subprocess.run([*argv, "--kubeconfig", str(config)],
                            env=dict(os.environ, HELM_DRIVER="secret"), capture_output=True, text=True, timeout=20)
                        self.assertEqual(result.returncode, 0, result.stderr)
                        rows = json.loads(result.stdout)
                        self.assertEqual(len(rows), 1)
                        self.assertEqual(rows[0]["name"], "rahmati-task-api")
                        self.assertEqual(rows[0]["status"], status)
                self.assertIn("/api/v1/namespaces/rahmati-app-dev/secrets", state["requests"])
            finally:
                server.shutdown()
                thread.join(timeout=5)


class OwnershipTests(unittest.TestCase):
    def test_missing_json_is_normalized_but_malformed_json_is_rejected(self):
        self.assertEqual(guard.app_json_object(" \n"), {})
        for value in ("[]", "not JSON"):
            with self.assertRaises(ValueError):
                guard.app_json_object(value)

    def test_foreign_namespace_and_objects_are_rejected(self):
        self.assertTrue(guard.app_owned_namespace({}))
        self.assertFalse(guard.app_owned_namespace({"metadata": {"labels": {}}}))
        row = {"kind": "Deployment", "metadata": {"name": "task-api", "namespace": "rahmati-app-dev", "labels": {
            "app.kubernetes.io/part-of": guard.PROJECT, "app.kubernetes.io/managed-by": "Helm"}, "annotations": {
            "meta.helm.sh/release-name": "rahmati-task-api", "meta.helm.sh/release-namespace": "rahmati-app-dev"}}}
        self.assertTrue(guard.app_owned_objects(row, "rahmati-app-dev"))
        self.assertFalse(guard.app_owned_objects(row, "rahmati-app-prod"))
        row["metadata"]["annotations"]["meta.helm.sh/release-name"] = "another-release"
        self.assertFalse(guard.app_owned_objects({"kind": "List", "items": [row]}, "rahmati-app-dev"))

    def test_credentials_require_ownership_namespace_and_valid_data(self):
        secret = {"type": "Opaque", "metadata": {"name": "task-api-credentials", "namespace": "rahmati-app-dev", "labels": {
            "app.kubernetes.io/part-of": guard.PROJECT, "app.kubernetes.io/managed-by": "Ansible"}},
            "data": {"APP_API_TOKEN": base64.b64encode(b"a" * 48).decode()}}
        self.assertTrue(guard.app_valid_secret(secret, "rahmati-app-dev"))
        self.assertFalse(guard.app_valid_secret(secret, "rahmati-app-prod"))
        for token in ("!bad-base64!", base64.b64encode(b"short").decode(), base64.b64encode(b"x" * 129).decode()):
            broken = copy.deepcopy(secret)
            broken["data"]["APP_API_TOKEN"] = token
            self.assertFalse(guard.app_valid_secret(broken, "rahmati-app-dev"))

    def test_unready_or_foreign_cluster_is_rejected(self):
        nodes = {"items": [{"metadata": {"name": name}, "status": {"addresses": [{"type": "InternalIP", "address": ip}],
            "conditions": [{"type": "Ready", "status": "True"}]}}
            for name, ip in (("rahmatik8smaster01", "10.20.30.100"), ("rahmatik8sworker01", "10.20.30.234"))]}
        self.assertTrue(guard.app_cluster_ready(nodes))
        nodes["items"][1]["status"]["conditions"][0]["status"] = "False"
        self.assertFalse(guard.app_cluster_ready(nodes))
        self.assertFalse(guard.app_cluster_ready({"items": []}))


class ArchiveTests(unittest.TestCase):
    def test_official_archive_and_extracted_binary_are_both_locked(self):
        lock = json.loads((ROOT / "helm-lock.json").read_text())
        archive = ROOT / "vendor" / lock["archive"]
        if not archive.exists():
            self.skipTest("Vendor archive is distributed separately from Git")
        binary = installer.verified_binary(archive, lock)
        self.assertEqual(installer.digest(binary), lock["binary_sha256"])
        wrong = dict(lock, archive_sha256="0" * 64)
        with self.assertRaisesRegex(ValueError, "archive checksum"):
            installer.verified_binary(archive, wrong)
        with self.assertRaisesRegex(ValueError, "binary checksum"):
            installer.verified_binary(archive, dict(lock, binary_sha256="0" * 64))


class LiveProbeTests(unittest.TestCase):
    def test_the_actual_in_pod_probe_against_a_real_api_process(self):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        token = "test-key-for-helm-probe-" + "a" * 32
        env = dict(os.environ, APP_ENV="test", APP_API_TOKEN=token)
        process = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)],
                                   cwd=PROJECT / "04_application", env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        original = urllib.request.urlopen
        base = "http://127.0.0.1:" + str(port)
        try:
            for attempt in range(80):
                try:
                    with original(base + "/health", timeout=1) as response:
                        self.assertEqual(response.status, 200)
                    break
                except OSError:
                    if process.poll() is not None:
                        self.fail("API process stopped before startup")
                    time.sleep(0.1)
            else:
                self.fail("API startup timed out")
            def local_service(request, *args, **kwargs):
                require_host = urlsplit(request.full_url)
                self.assertEqual(require_host.hostname, "task-api.rahmati-app-dev.svc.cluster.local")
                rewritten = urllib.request.Request(base + require_host.path, data=request.data,
                    headers=dict(request.header_items()), method=request.get_method())
                return original(rewritten, *args, **kwargs)
            output = io.StringIO()
            with patch.dict(os.environ, {"APP_API_TOKEN": token, "POD_TEST_NAMESPACE": "rahmati-app-dev"}), patch("urllib.request.urlopen", local_service), contextlib.redirect_stdout(output):
                exec(verifier.POD_CHECK, {})
            self.assertNotIn(token, output.getvalue())
            self.assertEqual(json.loads(output.getvalue())["authenticated_crud"], "passed")
            with original(base + "/tasks", timeout=3) as response:
                self.assertEqual(json.load(response)["count"], 0)
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)


if __name__ == "__main__":
    unittest.main()

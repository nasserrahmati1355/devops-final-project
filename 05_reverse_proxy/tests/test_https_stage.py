import base64
import copy
import importlib.util
import json
import hashlib
import os
from pathlib import Path
import socket
import ssl
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
import urllib.request

import yaml

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parent
CHART = ROOT / "charts" / "rahmati-ingress"
HELM = os.environ.get("HELM_TEST_BINARY", str(PROJECT / "09_kubernetes/.tools/helm/helm"))
TRAEFIK = os.environ.get("TRAEFIK_TEST_BINARY")
OPENSSL = os.environ.get("OPENSSL_TEST_BINARY", "openssl")


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


cluster = load("https_cluster", ROOT / "https_cluster.py")
external = load("https_verifier", ROOT / "verify_https.py")


def render():
    result = subprocess.run([HELM, "template", "rahmati-ingress", str(CHART), "--namespace", "rahmati-app-prod"],
                            text=True, capture_output=True, check=True)
    return {row["kind"]: row for row in yaml.safe_load_all(result.stdout) if row}


class ChartTests(unittest.TestCase):
    def test_rendered_ports_identity_digest_and_small_resource_budget(self):
        rows = render()
        self.assertEqual(set(rows), {"ConfigMap", "Deployment", "ServiceAccount", "Role", "RoleBinding", "ClusterRole", "ClusterRoleBinding", "IngressClass"})
        spec = rows["Deployment"]["spec"]
        self.assertEqual(spec["replicas"], 1)
        self.assertEqual(spec["strategy"]["type"], "Recreate")
        pod = spec["template"]["spec"]
        self.assertEqual(pod["nodeSelector"]["kubernetes.io/hostname"], cluster.WORKER)
        self.assertEqual(pod["securityContext"]["runAsUser"], 65532)
        container = pod["containers"][0]
        lock = json.loads((ROOT / "traefik-image-candidate.json").read_text())
        self.assertEqual(container["image"], lock["repository"] + "@" + lock["digest"])
        self.assertEqual({p["hostPort"]: p["containerPort"] for p in container["ports"] if "hostPort" in p}, {80: 8000, 443: 8443})
        self.assertEqual(container["resources"]["limits"]["memory"], "192Mi")
        self.assertTrue(container["securityContext"]["readOnlyRootFilesystem"])
        self.assertEqual(container["securityContext"]["capabilities"]["drop"], ["ALL"])
        self.assertNotIn("hostNetwork", pod)
        args = container["args"]
        self.assertIn("--entrypoints.web.http.redirections.entrypoint.to=:443", args)
        self.assertIn("--providers.kubernetesingress.namespaces=rahmati-app-prod", args)
        self.assertIn("--api.insecure=false", args)
        config = yaml.safe_load(rows["ConfigMap"]["data"]["dynamic.yaml"])
        self.assertEqual(config["tls"]["stores"]["default"]["defaultCertificate"], {"certFile": "/certs/tls.crt", "keyFile": "/certs/tls.key"})

    def test_rbac_has_no_cluster_secret_access_or_writes_to_other_objects(self):
        rows = render()
        for rule in rows["ClusterRole"]["rules"]:
            self.assertNotIn("secrets", rule["resources"])
            self.assertTrue(set(rule["verbs"]) <= {"get", "list", "watch"})
        for rule in rows["Role"]["rules"]:
            if "update" in rule["verbs"] or "patch" in rule["verbs"]:
                self.assertEqual(rule["resources"], ["ingresses/status"])
                self.assertEqual(rule["resourceNames"], ["task-api", "grafana"])
        self.assertNotIn("ingressclass.kubernetes.io/is-default-class", rows["IngressClass"]["metadata"].get("annotations", {}))

    def test_wrong_scope_unpinned_image_or_unknown_setting_is_rejected(self):
        for extra in (("--namespace", "default"), ("--set", "image=traefik:latest"), ("--set", "tlsKey=forbidden")):
            result = subprocess.run([HELM, "template", "rahmati-ingress", str(CHART), "--namespace", "rahmati-app-prod", *extra],
                                    text=True, capture_output=True)
            self.assertNotEqual(result.returncode, 0)


class OwnershipTests(unittest.TestCase):
    def test_foreign_helm_metadata_and_wrong_scope_fail(self):
        obj = {"metadata": {"namespace": cluster.NAMESPACE, "labels": {
            "app.kubernetes.io/part-of": cluster.PROJECT, "app.kubernetes.io/managed-by": "Helm"},
            "annotations": {"meta.helm.sh/release-name": cluster.RELEASE, "meta.helm.sh/release-namespace": cluster.NAMESPACE}}}
        self.assertTrue(cluster.owned(obj))
        self.assertFalse(cluster.owned(obj, scoped=False))
        obj["metadata"]["annotations"]["meta.helm.sh/release-name"] = "other"
        self.assertFalse(cluster.owned(obj))

    def test_foreign_host_port_claims_are_not_deleted_or_adopted(self):
        pod = {"metadata": {"namespace": "other", "labels": {}}, "status": {"phase": "Running"},
               "spec": {"nodeName": cluster.WORKER, "containers": [{"ports": [{"hostPort": 443}]}]}}
        with self.assertRaisesRegex(ValueError, "foreign Pod"):
            cluster.ports_unclaimed({"items": [pod]})
        pod["metadata"] = {"namespace": cluster.NAMESPACE, "labels": {
            "app.kubernetes.io/instance": cluster.RELEASE, "app.kubernetes.io/part-of": cluster.PROJECT}}
        cluster.ports_unclaimed({"items": [pod]})

    def test_tls_secret_requires_owned_metadata_and_exact_pair(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            key, cert = root / "key", root / "cert"
            key.write_bytes(b"private-fixture")
            cert.write_bytes(b"public-fixture")
            secret = {"type": "kubernetes.io/tls", "immutable": True, "metadata": {"name": cluster.TLS_NAME,
                "namespace": cluster.NAMESPACE, "labels": {"app.kubernetes.io/part-of": cluster.PROJECT,
                "app.kubernetes.io/managed-by": "Ansible"}}, "data": {
                "tls.key": base64.b64encode(key.read_bytes()).decode(), "tls.crt": base64.b64encode(cert.read_bytes()).decode()}}
            self.assertTrue(cluster.tls_secret_valid(secret, key, cert))
            secret["data"]["tls.key"] = base64.b64encode(b"different").decode()
            self.assertFalse(cluster.tls_secret_valid(secret, key, cert))

    def test_foreign_or_incomplete_tls_directory_stops_before_openssl(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(cluster, "run") as runner:
            root = Path(directory)
            with self.assertRaisesRegex(ValueError, "ownership"):
                cluster.ensure_certificate("install", root)
            (root / "owner.json").write_text(json.dumps({"project": cluster.PROJECT, "purpose": "worker-public-https", "public_ip": cluster.PUBLIC_IP}))
            (root / "server.key").write_text("incomplete fixture")
            with self.assertRaisesRegex(ValueError, "Incomplete"):
                cluster.ensure_certificate("install", root)
            runner.assert_not_called()

    def test_wrong_environment_or_image_is_not_exposed(self):
        values = {"app": {"environment": "prod"}, "image": {"repository": cluster.APP_IMAGE.split("@")[0],
            "digest": cluster.APP_IMAGE.split("@")[1]}, "replicaCount": 1, "workerHostname": cluster.WORKER,
            "auth": {"existingSecret": "task-api-credentials"}}
        self.assertTrue(cluster.app_values_valid(values))
        values["app"]["environment"] = "dev"
        self.assertFalse(cluster.app_values_valid(values))


class CryptoCommandTests(unittest.TestCase):
    def test_real_certificate_generation_validation_and_reuse(self):
        original = cluster.run
        def openssl_run(arguments, *args, **kwargs):
            return original([OPENSSL, *arguments[1:]], *args, **kwargs)
        with tempfile.TemporaryDirectory() as directory, patch.object(cluster, "run", side_effect=openssl_run):
            path = Path(directory) / "tls"
            key, cert, created = cluster.ensure_certificate("install", path)
            self.assertTrue(created)
            before = cert.read_bytes()
            reused_key, reused_cert, created_again = cluster.ensure_certificate("check", path)
            self.assertFalse(created_again)
            self.assertEqual(reused_cert.read_bytes(), before)
            self.assertEqual(key, reused_key)
            self.assertTrue(key.is_file())

    def test_production_demo_commands_stop_before_connecting(self):
        bash = os.environ.get("BASH_TEST_BINARY", "bash")
        for mode in ("upgrade-demo", "rollback"):
            result = subprocess.run([bash, (PROJECT / "06_ansible/run-app.sh").as_posix(), mode, "prod", "1"],
                                    capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 2)
            self.assertIn("Use dev", result.stderr)
            self.assertNotIn("Enter passphrase", result.stdout)


class OrchestrationTests(unittest.TestCase):
    def exercise(self, mode, enabled=True, release_status="deployed", foreign=False):
        commands = []
        state = {"enabled": enabled}
        def metadata(name):
            return {"name": name, "namespace": cluster.NAMESPACE, "labels": {
                "app.kubernetes.io/part-of": cluster.PROJECT, "app.kubernetes.io/managed-by": "Helm"},
                "annotations": {"meta.helm.sh/release-name": cluster.RELEASE, "meta.helm.sh/release-namespace": cluster.NAMESPACE}}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            key, cert = root / "key", root / "cert"
            key.write_bytes(b"unit-test-key"); cert.write_text("unit-test-cert")
            def get(kind, name, scoped=True):
                if kind == "secret":
                    return {"type": "kubernetes.io/tls", "immutable": True, "metadata": {"name": cluster.TLS_NAME,
                        "namespace": cluster.NAMESPACE, "labels": {"app.kubernetes.io/part-of": cluster.PROJECT,
                        "app.kubernetes.io/managed-by": "Ansible"}}, "data": {
                        "tls.key": base64.b64encode(key.read_bytes()).decode(), "tls.crt": base64.b64encode(cert.read_bytes()).decode()}}
                if kind == "namespace":
                    return {"metadata": {"labels": {"app.kubernetes.io/part-of": cluster.PROJECT}}}
                meta = metadata(name)
                if not scoped: meta.pop("namespace")
                if foreign: meta["annotations"]["meta.helm.sh/release-name"] = "foreign"
                if kind == "ingress":
                    meta["annotations"]["meta.helm.sh/release-name"] = "rahmati-task-api"
                    return {"metadata": meta, "spec": {"ingressClassName": "rahmati-traefik", "tls": [{"secretName": cluster.TLS_NAME}]}}
                if kind == "deployment":
                    return {"metadata": meta, "status": {"readyReplicas": 1}, "spec": {"replicas": 1,
                        "template": {"spec": {"containers": [{"image": cluster.IMAGE}], "nodeSelector": {"kubernetes.io/hostname": cluster.WORKER}}}}}
                return {"metadata": meta}
            def run(args, *_, **__):
                args = [str(a) for a in args]
                commands.append(args)
                if args[0] == cluster.HELM:
                    if args[1:3] == ["get", "values"]:
                        return json.dumps({"app": {"environment": "prod"}, "image": {
                            "repository": cluster.APP_IMAGE.split("@")[0], "digest": cluster.APP_IMAGE.split("@")[1]},
                            "replicaCount": 1, "workerHostname": cluster.WORKER, "auth": {"existingSecret": "task-api-credentials"},
                            "ingress": {"enabled": state["enabled"], "className": "rahmati-traefik", "tlsSecret": cluster.TLS_NAME, "host": ""}})
                    if args[1] == "list": return json.dumps([{"status": release_status, "chart": "rahmati-ingress-0.11.0"}])
                    if args[1] == "history": return "[]"
                    if args[1] == "upgrade": state["enabled"] = True
                    return ""
                if args[0] == "python3": return json.dumps({"environment": "prod"})
                raise AssertionError("Unexpected command")
            def kube(*args, **kwargs):
                commands.append(["kubectl", *args])
                if args[:2] == ("get", "pods"): return '{"items": []}'
                return ""
            with patch.object(cluster, "verify_master"), patch.object(cluster, "get", get), patch.object(cluster, "run", run), patch.object(cluster, "kube", kube), \
                    patch.object(cluster, "ensure_certificate", return_value=(key, cert, False)), \
                    patch.object(cluster.ssl, "PEM_cert_to_DER_cert", return_value=b"fixture"), patch.object(cluster, "ACTIONS", []), patch.dict(os.environ):
                try:
                    report = cluster.manage(mode)
                except ValueError as exc:
                    return None, commands, str(exc)
                return report, commands, None

    def test_check_and_repeat_install_do_not_replay_helm_changes(self):
        for mode in ("check", "install"):
            report, commands, error = self.exercise(mode)
            self.assertIsNone(error)
            self.assertEqual(report["actions"], [])
            self.assertFalse(any(c[0] == cluster.HELM and c[1] in ("install", "upgrade", "rollback", "uninstall") for c in commands))
            self.assertFalse(any(c[:2] == ["kubectl", "create"] for c in commands))

    def test_resume_enables_only_the_missing_application_ingress(self):
        report, commands, error = self.exercise("install", enabled=False)
        self.assertIsNone(error)
        upgrades = [c for c in commands if c[:2] == [cluster.HELM, "upgrade"]]
        self.assertEqual(len(upgrades), 1)
        self.assertIn("--reuse-values", upgrades[0])
        self.assertIn("application_ingress_enabled", report["actions"])

    def test_missing_enablement_failed_release_and_foreign_ownership_stop(self):
        for options in ({"mode": "check", "enabled": False}, {"mode": "install", "release_status": "failed"}, {"mode": "install", "foreign": True}):
            report, commands, error = self.exercise(**options)
            self.assertIsNotNone(error)
            self.assertIsNone(report)
            self.assertFalse(any(c[0] == cluster.HELM and c[1] in ("install", "upgrade", "rollback", "uninstall") for c in commands))


@unittest.skipUnless(TRAEFIK, "Set TRAEFIK_TEST_BINARY for the native TLS integration test")
class NativeTLSIntegrationTests(unittest.TestCase):
    def test_default_certificate_ip_validation_and_redirect_with_real_traefik_and_api(self):
        def unused_port():
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                return sock.getsockname()[1]
        http_port, tls_port, ping_port, api_port = [unused_port() for _ in range(4)]
        processes = []
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cert, key = root / "server.crt", root / "server.key"
            subprocess.run(cluster.certificate_arguments(root, OPENSSL, "127.0.0.1"), capture_output=True, check=True)
            config = yaml.safe_load(render()["ConfigMap"]["data"]["dynamic.yaml"])
            config["tls"]["stores"]["default"]["defaultCertificate"] = {"certFile": str(cert), "keyFile": str(key)}
            config["http"] = {"routers": {"probe": {"rule": "PathPrefix(`/`)", "entryPoints": ["websecure"],
                "service": "probe", "tls": {}}}, "services": {"probe": {"loadBalancer": {"servers": [{"url": "http://127.0.0.1:" + str(api_port)}]}}}}
            dynamic = root / "dynamic.yaml"
            dynamic.write_text(yaml.safe_dump(config))
            kubeconfig = root / "kubeconfig"
            kubeconfig.write_text(yaml.safe_dump({"apiVersion": "v1", "kind": "Config", "current-context": "local",
                "clusters": [{"name": "local", "cluster": {"server": "http://127.0.0.1:" + str(api_port)}}],
                "contexts": [{"name": "local", "context": {"cluster": "local", "user": "local"}}], "users": [{"name": "local", "user": {}}]}))
            args = render()["Deployment"]["spec"]["template"]["spec"]["containers"][0]["args"]
            replacements = {"--entrypoints.web.address=": "127.0.0.1:" + str(http_port),
                "--entrypoints.websecure.address=": "127.0.0.1:" + str(tls_port),
                "--entrypoints.ping.address=": "127.0.0.1:" + str(ping_port),
                "--entrypoints.web.http.redirections.entrypoint.to=": ":" + str(tls_port),
                "--providers.file.filename=": str(dynamic)}
            args = [next((prefix + value for prefix, value in replacements.items() if arg.startswith(prefix)), arg) for arg in args]
            args += ["--providers.kubernetesingress.endpoint=http://127.0.0.1:" + str(api_port)]
            env = dict(os.environ, APP_ENV="prod", APP_MESSAGE="Rahmati task API - production", APP_API_TOKEN="integration-" + "a" * 40,
                       KUBECONFIG=str(kubeconfig))
            with (root / "process.log").open("w+") as log:
                try:
                    processes.append(subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(api_port)],
                        cwd=PROJECT / "04_application", env=env, stdout=log, stderr=log, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)))
                    processes.append(subprocess.Popen([TRAEFIK, *args], env=env, stdout=log, stderr=log, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)))
                    for attempt in range(70):
                        try:
                            report = external.verify("127.0.0.1", cert, http_port, tls_port)
                            break
                        except (OSError, ValueError):
                            if any(process.poll() is not None for process in processes):
                                log.flush(); log.seek(0)
                                self.fail(log.read()[-3500:])
                            time.sleep(.15)
                    else:
                        log.flush(); log.seek(0)
                        self.fail("TLS startup verification timed out: " + log.read()[-3500:])
                    self.assertEqual(report["certificate_and_ip_validation"], "passed")
                    self.assertEqual(report["http_to_https_redirect"], "passed")
                    context = ssl.create_default_context(cafile=str(cert))
                    with socket.create_connection(("127.0.0.1", tls_port), timeout=3) as sock:
                        with self.assertRaises(ssl.SSLCertVerificationError):
                            context.wrap_socket(sock, server_hostname="127.0.0.2")
                    with socket.create_connection(("127.0.0.1", tls_port), timeout=3) as sock:
                        with self.assertRaises(ssl.SSLCertVerificationError):
                            ssl.create_default_context().wrap_socket(sock, server_hostname="127.0.0.1")
                finally:
                    for process in processes:
                        process.terminate()
                    for process in processes:
                        try:
                            process.wait(timeout=5)
                        except subprocess.TimeoutExpired:
                            process.kill(); process.wait(timeout=5)


if __name__ == "__main__":
    unittest.main()

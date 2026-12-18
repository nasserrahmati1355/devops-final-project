from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import importlib.util
import json
import os
from pathlib import Path
import ssl
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
BASH = os.environ.get("BASH_TEST_BINARY", "bash")
OPENSSL = os.environ.get("OPENSSL_TEST_BINARY", "openssl")
spec = importlib.util.spec_from_file_location("health_probe", ROOT / "health_probe.py")
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)


def shell_path(path):
    value = str(path).replace("\\", "/")
    return "/" + value[0].lower() + value[2:] if os.name == "nt" else value


def script(path, text):
    with path.open("w", newline="\n") as handle:
        handle.write(text)
    path.chmod(0o755)


class BashHealthTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        cls.work = Path(cls.directory.name)
        cls.cert = cls.work / "server.crt"
        cls.key = cls.work / "server.key"
        subprocess.run([OPENSSL, "req", "-x509", "-newkey", "rsa:2048", "-sha256", "-nodes", "-days", "1",
            "-subj", "/CN=127.0.0.1", "-addext", "subjectAltName=IP:127.0.0.1",
            "-addext", "basicConstraints=critical,CA:FALSE", "-keyout", str(cls.key), "-out", str(cls.cert)],
            capture_output=True, check=True)

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_GET(self):
                if self.path == "/health":
                    status, value = 200, {"status": "ok", "version": "0.8.0"}
                elif self.path == "/wrong":
                    status, value = 200, {"status": "bad"}
                else:
                    status, value = 404, {"detail": "Not found"}
                body = json.dumps(value).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(cls.cert, cls.key)
        cls.server.socket = context.wrap_socket(cls.server.socket, server_side=True)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.bin = cls.work / "bin"
        cls.bin.mkdir()
        python = str(Path(sys.executable)).replace("\\", "/")
        script(cls.bin / "python3", '#!/usr/bin/env bash\nexec "' + python + '" "$@"\n')
        body = json.dumps({"status": "ok", "version": "0.8.0", "namespace": probe.NAMESPACE,
                           "node": "rahmatik8sworker01", "pod": "task-api-fixture"})
        script(cls.bin / "ssh", '''#!/usr/bin/env bash
printf 'called\n' >> "$HEALTH_FIXTURE_CALLS"
if [[ "${*: -1}" == 'cat /etc/rahmati-devops/tls/server.crt' ]]; then
  cat "$HEALTH_FIXTURE_CERT"; exit 0
fi
cat >/dev/null
case "${HEALTH_FIXTURE_MODE:-ok}" in
  fail) echo 'fixture SSH failure' >&2; exit 255 ;;
  malformed) echo 'not JSON'; exit 0 ;;
esac
printf '%s\n' ''' + "'" + body + "'\n")

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)
        cls.directory.cleanup()

    def check(self, mode="ok", path="/health", host="127.0.0.1", extra=()):
        calls = self.work / ("calls-" + self.id().split(".")[-1])
        env = dict(os.environ, HEALTH_FIXTURE_MODE=mode, HEALTH_FIXTURE_CALLS=shell_path(calls),
                   HEALTH_FIXTURE_CERT=shell_path(self.cert), HEALTH_FIXTURE_BIN=shell_path(self.bin))
        command = [BASH, "-c", 'export PATH="$HEALTH_FIXTURE_BIN:$PATH"; bash "$@"', "health-test",
                   shell_path(ROOT / "health_check.sh"), "--external-url", "https://" + host + ":" + str(self.server.server_port) + path,
                   "--ca-file", shell_path(self.cert), *extra]
        return subprocess.run(command, env=env, text=True, capture_output=True, stdin=subprocess.DEVNULL, timeout=25), calls

    def test_real_trusted_https_and_valid_internal_result_exit_zero(self):
        result, calls = self.check()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("PASS internal", result.stdout)
        self.assertIn("PASS external", result.stdout)
        self.assertIn("RESULT: PASS", result.stdout)
        self.assertTrue(calls.is_file())

    def test_http404_returns_one_while_internal_check_still_passes(self):
        result, _ = self.check(path="/missing")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("PASS internal", result.stdout)
        self.assertIn("HTTP 404", result.stderr)

    def test_ssh_failure_does_not_skip_external_check_and_returns_one(self):
        result, _ = self.check(mode="fail")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("FAIL internal", result.stdout)
        self.assertIn("PASS external", result.stdout)

    def test_malformed_internal_json_returns_one(self):
        result, _ = self.check(mode="malformed")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("FAIL internal", result.stdout)

    def test_wrong_json_with_http200_is_not_accepted(self):
        result, _ = self.check(path="/wrong")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("Unexpected external health", result.stderr)

    def test_certificate_hostname_mismatch_is_not_bypassed(self):
        result, _ = self.check(host="localhost")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("FAIL external", result.stdout)

    def test_invalid_internal_path_fails_usage_before_ssh(self):
        result, calls = self.check(extra=("--internal-path", "/health;touch_bad"))
        self.assertEqual(result.returncode, 2)
        self.assertFalse(calls.exists())

    def test_missing_ca_fetches_only_public_certificate_over_ssh(self):
        result, calls = self.check(extra=("--ca-file", shell_path(self.work / "absent.crt")))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(len(calls.read_text().splitlines()), 2)


class InternalOwnershipTests(unittest.TestCase):
    def test_foreign_deployment_stops_before_exec(self):
        marker = json.dumps({"project": probe.PROJECT, "node_name": "rahmatik8smaster01", "endpoint": "10.20.30.100:6443"})
        with patch.object(probe.Path, "read_text", return_value=marker), patch.object(probe, "kube", return_value='{"metadata": {}}') as kube:
            with self.assertRaisesRegex(ValueError, "ownership"):
                probe.internal("/health")
            self.assertEqual(kube.call_count, 1)

    def test_url_rejects_http_credentials_and_query(self):
        for url in ("http://127.0.0.1/health", "https://user:private@host/health", "https://host/health?key=private"):
            with self.assertRaises(ValueError):
                probe.url_valid(url)


if __name__ == "__main__":
    unittest.main()

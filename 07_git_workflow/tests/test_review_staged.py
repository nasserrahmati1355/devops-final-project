import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("review_staged", ROOT / "07_git_workflow/review_staged.py")
reviewer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reviewer)


class IndexReviewTests(unittest.TestCase):
    def test_public_fingerprint_and_certificate_are_not_private_keys(self):
        text = b'SHA256:public-fingerprint\n-----BEGIN CERTIFICATE-----\npublic\n'
        self.assertEqual(reviewer.problems("05_reverse_proxy/evidence.md", "100644", text), [])

    def test_private_key_and_known_token_are_blocked_without_echoing_values(self):
        private = b"-----BEGIN " + b"OPENSSH PRIVATE KEY-----\nprivate-content"
        token = b"ghp_" + b"X" * 36
        for value in (private, token):
            issues = reviewer.problems("README.md", "100644", value)
            self.assertTrue(issues)
            self.assertNotIn(value.decode(), str(issues))

    def test_generated_credentials_archives_and_unexpected_reports_are_blocked(self):
        for name in ("04_application/.env", "06_ansible/artifacts/state.json", "07_git_workflow/.tools/gh",
                     "09_kubernetes/kubectl_output/secrets.yaml", "01_linux_infra/audit_output/extra.txt",
                     "04_application/server.key", "11_documentation/backup.tar.gz"):
            self.assertTrue(reviewer.problems(name, "100644", b""), name)
        self.assertFalse(reviewer.problems("04_application/.env.example", "100644", b"APP_ENV=dev"))

    def test_symlink_and_outside_source_are_blocked(self):
        self.assertTrue(reviewer.problems("README.md", "120000", b"/private/file"))
        self.assertTrue(reviewer.problems("personal.txt", "100644", b""))

    def test_expected_reports_and_locked_wheels_are_allowed(self):
        for name in ("01_linux_infra/audit_output/rahmatik8sworker01.txt",
                     "09_kubernetes/kubectl_output/helm-history-dev.json",
                     "04_application/wheelhouse/example.whl"):
            self.assertEqual(reviewer.problems(name, "100644", b"public"), [], name)

    def test_real_index_is_checked_even_after_working_tree_is_cleaned(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            subprocess.run(["git", "init", str(root)], check=True, capture_output=True)
            path = root / "README.md"
            path.write_bytes(b"ghp_" + b"Y" * 36)
            subprocess.run(["git", "-C", str(root), "add", "README.md"], check=True, capture_output=True)
            path.write_text("clean working tree version")
            count, failures = reviewer.review(root)
            self.assertEqual(count, 1)
            self.assertEqual(failures[0][0], "README.md")
            self.assertIn("GitHub credential pattern", failures[0][1])


if __name__ == "__main__":
    unittest.main()

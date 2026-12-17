"""Exercise agent ownership, key gating and command ordering with fake CLIs only."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
GIT_BASH=Path('C:/Program Files/Git/bin/bash.exe')
BASH=str(GIT_BASH) if GIT_BASH.is_file() else shutil.which('bash')
FINGERPRINT='SHA256:vqvUNU6TrtTuw3FeUaOlvm3R6dO+x8H/e3c49BMnVBY'


@unittest.skipUnless(BASH,'Bash required for isolated wrapper execution')
class ClusterRunnerTests(unittest.TestCase):
    def execute(self,mode='check',**settings):
        with tempfile.TemporaryDirectory() as directory:
            directory=Path(directory);bin_dir=directory/'bin';bin_dir.mkdir();log=directory/'calls.log'
            scripts={
                'ssh-agent': '''
printf 'agent|%s|%s\\n' "$*" "${SSH_AGENT_PID:-}" >> "$CLUSTER_TEST_LOG"
if [[ "$1" == -s ]]; then
 printf '%s\\n' 'SSH_AUTH_SOCK=/tmp/project-test-agent; export SSH_AUTH_SOCK; SSH_AGENT_PID=12345; export SSH_AGENT_PID;'
elif [[ "$1" == -k ]]; then [[ "$SSH_AGENT_PID" == 12345 ]]; else exit 91; fi
''',
                'ssh-add': '''
printf 'add|%s|%s\\n' "$*" "${SSH_AGENT_PID:-}" >> "$CLUSTER_TEST_LOG"
if [[ "$1" == -l ]]; then printf '256 %s test-key (ED25519)\\n' "$CLUSTER_TEST_FINGERPRINT";
else exit "${CLUSTER_TEST_UNLOCK_RC:-0}"; fi
''',
                'ansible': '''
printf 'ping|%s|%s\\n' "$*" "${SSH_AGENT_PID:-}" >> "$CLUSTER_TEST_LOG"
exit "${CLUSTER_TEST_PING_RC:-0}"
''',
                'ansible-playbook': '''
printf 'playbook|%s|%s\\n' "$*" "${SSH_AGENT_PID:-}" >> "$CLUSTER_TEST_LOG"
if [[ "$*" == *--syntax-check* ]]; then exit 0; else exit "${CLUSTER_TEST_BOOTSTRAP_RC:-0}"; fi
'''}
            for name,body in scripts.items():
                path=bin_dir/name;path.write_text('#!/usr/bin/env bash\nset -eu\n'+body);path.chmod(0o755)
            env=os.environ.copy()
            env.update(CLUSTER_TEST_BIN=bin_dir.as_posix(),CLUSTER_TEST_LOG=log.as_posix(),
                       CLUSTER_TEST_SCRIPT=(ROOT/'run-cluster.sh').as_posix(),CLUSTER_TEST_MODE=mode,
                       CLUSTER_TEST_FINGERPRINT=FINGERPRINT)
            env.update(settings)
            harness='''
cluster_test_bin="$CLUSTER_TEST_BIN"
if command -v cygpath >/dev/null; then cluster_test_bin=$(cygpath -u "$cluster_test_bin"); fi
export PATH="$cluster_test_bin:$PATH"
# Refuse to execute if any fake CLI has not won PATH lookup.
for cluster_test_command in ssh-agent ssh-add ansible ansible-playbook; do
 [[ "$(command -v "$cluster_test_command")" == "$cluster_test_bin/$cluster_test_command" ]] || exit 99
done
bash "$CLUSTER_TEST_SCRIPT" "$CLUSTER_TEST_MODE"
'''
            result=subprocess.run([BASH,'-c',harness],env=env,text=True,capture_output=True,timeout=30)
            calls=log.read_text().splitlines() if log.exists() else []
            self.assertNotEqual(result.returncode,99,result.stderr)
            return result,calls

    def test_check_uses_one_own_agent_and_never_bootstraps(self):
        result,calls=self.execute()
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(sum(x.startswith('agent|-s|') for x in calls),1)
        self.assertEqual(sum(x=='agent|-k|12345' for x in calls),1)
        self.assertTrue(any(x.startswith('add|-t 2h ') and x.endswith('|12345') for x in calls))
        self.assertTrue(any(x.startswith('ping|') and x.endswith('|12345') for x in calls))
        self.assertFalse(any(x.startswith('playbook|') for x in calls))

    def test_bootstrap_checks_syntax_then_connectivity_then_runs_with_same_agent(self):
        result,calls=self.execute('bootstrap')
        self.assertEqual(result.returncode,0,result.stderr)
        plays=[x for x in calls if x.startswith('playbook|')]
        self.assertEqual(len(plays),2)
        self.assertIn('--syntax-check',plays[0])
        self.assertNotIn('--syntax-check',plays[1]);self.assertTrue(plays[1].endswith('|12345'))
        ping_index=next(i for i,x in enumerate(calls) if x.startswith('ping|'))
        self.assertLess(ping_index,calls.index(plays[1]))
        self.assertEqual(calls[-1],'agent|-k|12345')

    def test_failed_connectivity_stops_bootstrap_and_preserves_failure_status(self):
        result,calls=self.execute('bootstrap',CLUSTER_TEST_PING_RC='7')
        self.assertEqual(result.returncode,7)
        self.assertEqual(sum(x.startswith('playbook|') for x in calls),1)
        self.assertEqual(calls[-1],'agent|-k|12345')

    def test_smoke_checks_syntax_then_connectivity_and_uses_one_agent(self):
        result,calls=self.execute('smoke')
        self.assertEqual(result.returncode,0,result.stderr)
        plays=[x for x in calls if x.startswith('playbook|')]
        self.assertEqual(len(plays),2)
        self.assertIn('smoke_network.yml --syntax-check',plays[0])
        self.assertTrue(plays[1].endswith('smoke_network.yml|12345'))
        self.assertLess(next(i for i,x in enumerate(calls) if x.startswith('ping|')),calls.index(plays[1]))
        self.assertEqual(sum(x.startswith('agent|-s|') for x in calls),1)
        self.assertEqual(calls[-1],'agent|-k|12345')

    def test_wrong_key_never_attempts_connection(self):
        result,calls=self.execute(CLUSTER_TEST_FINGERPRINT='SHA256:wrong')
        self.assertEqual(result.returncode,3)
        self.assertFalse(any(x.startswith('ping|') for x in calls))
        self.assertEqual(calls[-1],'agent|-k|12345')

    def test_cancelled_key_unlock_stops_before_connection_and_cleans_own_agent(self):
        result,calls=self.execute(CLUSTER_TEST_UNLOCK_RC='5')
        self.assertEqual(result.returncode,5)
        self.assertFalse(any(x.startswith('ping|') for x in calls))
        self.assertEqual(calls[-1],'agent|-k|12345')

    def test_unknown_mode_does_not_start_an_agent(self):
        result,calls=self.execute('unsupported')
        self.assertEqual(result.returncode,2)
        self.assertEqual(calls,[])


if __name__=='__main__': unittest.main()

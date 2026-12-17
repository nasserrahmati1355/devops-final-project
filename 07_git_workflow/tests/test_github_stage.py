"""Check account/config isolation, archive handling and publication boundaries."""
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import shlex
import sys
import tarfile
import tempfile
import unittest

import yaml

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('project_github',ROOT/'07_git_workflow/github.py')
helper=importlib.util.module_from_spec(spec);spec.loader.exec_module(helper)
GIT_BASH=Path('C:/Program Files/Git/bin/bash.exe')
BASH=str(GIT_BASH) if GIT_BASH.is_file() else shutil.which('bash')


class GitHubEnvironmentTests(unittest.TestCase):
    def test_authentication_and_git_configuration_are_isolated_from_existing_tokens(self):
        with tempfile.TemporaryDirectory() as directory:
            home=Path(directory)
            original={'HOME':str(home),'PATH':'original-path','GH_TOKEN':'existing-secret',
                      'GITHUB_TOKEN':'another-secret','GH_CONFIG_DIR':'other-account','GIT_CONFIG_GLOBAL':'normal-config'}
            env=helper.isolated_environment(home/'project/.tools/gh',home,original)
            self.assertNotIn('GH_TOKEN',env);self.assertNotIn('GITHUB_TOKEN',env)
            self.assertEqual(env['HOME'],original['HOME'])
            self.assertEqual(original['GH_TOKEN'],'existing-secret')
            self.assertEqual(env['GH_CONFIG_DIR'],str(home/'.config/rahmati-devops-final/gh'))
            self.assertEqual(env['GIT_CONFIG_GLOBAL'],str(home/'.config/rahmati-devops-final/gh/gitconfig'))
            self.assertEqual(original['GIT_CONFIG_GLOBAL'],'normal-config')

    def test_account_gate_rejects_different_login_or_reassigned_username(self):
        for account in ({'login':'another-user','id':1},{'login':helper.OWNER,'id':1}):
            def runner(*args,**kwargs): return subprocess.CompletedProcess(args[0],0,stdout=json.dumps(account))
            with self.subTest(account=account),self.assertRaises(ValueError):
                helper.require_account(Path('gh'),{},runner)
        def correct(*args,**kwargs):
            return subprocess.CompletedProcess(args[0],0,stdout=json.dumps({'login':helper.OWNER,'id':helper.OWNER_ID}))
        self.assertEqual(helper.require_account(Path('gh'),{},correct),helper.OWNER)

    def test_installer_checks_archive_and_extracts_only_the_expected_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);base=root/'07_git_workflow';(base/'vendor').mkdir(parents=True)
            binary=b'\x7fELFfake-test-binary';archive=base/'vendor/cli.tar.gz'
            with tarfile.open(archive,'w:gz') as tar:
                for name,data in [('release/bin/gh',binary),('../unrelated',b'never-extract')]:
                    member=tarfile.TarInfo(name);member.size=len(data);tar.addfile(member,io.BytesIO(data))
            lock={'archive':'cli.tar.gz','member':'release/bin/gh','sha256':helper.digest(archive),
                  'binary_sha256':hashlib.sha256(binary).hexdigest()}
            (base/'gh-cli-lock.json').write_text(json.dumps(lock))
            installed=helper.install_cli(root)
            self.assertEqual(installed.read_bytes(),binary)
            self.assertFalse((root/'unrelated').exists())
            installed.write_bytes(b'changed-cache')
            self.assertEqual(helper.install_cli(root).read_bytes(),binary)
            installed.unlink();archive.write_bytes(b'changed-archive')
            with self.assertRaises(ValueError): helper.install_cli(root)


class WorkflowTests(unittest.TestCase):
    def test_only_reviewed_main_push_can_publish_and_tests_have_no_write_token(self):
        workflow=yaml.load((ROOT/'.github/workflows/ci.yml').read_text(),Loader=yaml.BaseLoader)
        self.assertIn('pull_request',workflow['on']);self.assertNotIn('pull_request_target',workflow['on'])
        jobs=workflow['jobs']
        self.assertEqual(jobs['test']['permissions'],{'contents':'read'})
        self.assertEqual(jobs['publish']['needs'],'test')
        for condition in ("github.event_name == 'push'","github.ref == 'refs/heads/main'","github.repository == 'nasserrahmati1355/devops-final-project'"):
            self.assertIn(condition,jobs['publish']['if'])
        self.assertEqual(jobs['publish']['permissions']['packages'],'write')
        for job in jobs.values():
            checkout=job['steps'][0]
            self.assertRegex(checkout['uses'],r'^actions/checkout@[a-f0-9]{40}$')
            self.assertEqual(checkout['with']['persist-credentials'],'false')


@unittest.skipUnless(BASH and shutil.which('git'),'Bash and Git required for local branch tests')
class RepositoryPreparationTests(unittest.TestCase):
    def fixture(self,root):
        for name in ('07_git_workflow','04_application/app','04_application/artifacts','06_ansible','.github/workflows','10_cicd_gitops'):
            (root/name).mkdir(parents=True,exist_ok=True)
        shutil.copyfile(ROOT/'07_git_workflow/prepare-repository.sh',root/'07_git_workflow/prepare-repository.sh')
        shutil.copyfile(ROOT/'.gitignore',root/'.gitignore')
        (root/'VERSION').write_text('0.9.0\n')
        (root/'04_application/Dockerfile').write_text('FROM scratch\n')
        (root/'04_application/app/main.py').write_text('# Fixture application\n')
        (root/'04_application/artifacts/secret.env').write_text('FAKE_SECRET=not-a-real-secret\n')
        (root/'.github/workflows/ci.yml').write_text('name: fixture\n')
        (root/'10_cicd_gitops/README.md').write_text('fixture pipeline')
        (root/'06_ansible/README.md').write_text('fixture infrastructure')
        (root/'04_application/.env').write_text('FAKE_SECRET=not-a-real-secret\n')

    def environment(self):
        env=os.environ.copy();env.update(GIT_CONFIG_GLOBAL=os.devnull,GIT_CONFIG_NOSYSTEM='1')
        return env

    def test_real_baseline_and_feature_commits_exclude_local_credentials_and_state(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);self.fixture(root)
            script=root/'07_git_workflow/prepare-repository.sh'
            result=subprocess.run([BASH,script.as_posix()],env=self.environment(),capture_output=True,text=True,timeout=30)
            self.assertEqual(result.returncode,0,result.stderr)
            def git(*args): return subprocess.check_output(['git','-C',str(root),*args],env=self.environment(),text=True).strip()
            self.assertEqual(git('branch','--show-current'),'feature/task-api')
            self.assertEqual(git('rev-list','--count','HEAD'),'2')
            tracked=git('ls-files').splitlines()
            self.assertIn('04_application/app/main.py',tracked)
            self.assertNotIn('04_application/.env',tracked)
            self.assertNotIn('04_application/artifacts/secret.env',tracked)
            self.assertNotIn('04_application/app/main.py',git('ls-tree','-r','--name-only','main').splitlines())
            before=git('rev-parse','HEAD')
            retry=subprocess.run([BASH,script.as_posix()],env=self.environment(),capture_output=True,text=True,timeout=30)
            self.assertEqual(retry.returncode,3)
            self.assertEqual(git('rev-parse','HEAD'),before)

    def test_preparation_refuses_a_parent_repository_without_initializing_a_child(self):
        with tempfile.TemporaryDirectory() as directory:
            parent=Path(directory)
            subprocess.run(['git','-C',str(parent),'init'],env=self.environment(),check=True,capture_output=True)
            root=parent/'course';root.mkdir();self.fixture(root)
            result=subprocess.run([BASH,(root/'07_git_workflow/prepare-repository.sh').as_posix()],
                                  env=self.environment(),capture_output=True,text=True,timeout=30)
            self.assertEqual(result.returncode,3)
            self.assertFalse((root/'.git').exists())
            staged=subprocess.check_output(['git','-C',str(parent),'ls-files'],env=self.environment(),text=True)
            self.assertEqual(staged,'')


@unittest.skipUnless(BASH,'Bash required for isolated CI command tests')
class PublishScriptTests(unittest.TestCase):
    def execute(self,**settings):
        with tempfile.TemporaryDirectory() as directory:
            directory=Path(directory);bin_dir=directory/'bin';bin_dir.mkdir();log=directory/'calls.log'
            docker='''#!/usr/bin/env bash
set -eu
printf '%s\\n' "$*" >> "$CI_TEST_LOG"
case "$1" in
 login) cat >/dev/null ;;
 push) exit "${CI_TEST_PUSH_RC:-0}" ;;
 image) printf '["ghcr.io/nasserrahmati1355/rahmati-task-api@sha256:%s"]\\n' aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa ;;
esac
'''
            (bin_dir/'docker').write_bytes(docker.encode());(bin_dir/'docker').chmod(0o755)
            (bin_dir/'python3').write_bytes(('#!/usr/bin/env bash\nexec '+shlex.quote(Path(sys.executable).as_posix())+' "$@"\n').encode())
            (bin_dir/'python3').chmod(0o755)
            env=os.environ.copy();env.update(CI_TEST_BIN=bin_dir.as_posix(),CI_TEST_LOG=log.as_posix(),
                CI_TEST_SCRIPT=(ROOT/'10_cicd_gitops/ci.sh').as_posix(),GITHUB_ACTIONS='true',GITHUB_EVENT_NAME='push',
                GITHUB_REF='refs/heads/main',GITHUB_REPOSITORY='nasserrahmati1355/devops-final-project',
                GITHUB_SHA='b'*40,GHCR_TOKEN='synthetic-test-token',GITHUB_STEP_SUMMARY=(directory/'summary.md').as_posix())
            env.update(settings)
            harness='''
ci_test_bin="$CI_TEST_BIN"
if command -v cygpath >/dev/null; then ci_test_bin=$(cygpath -u "$ci_test_bin"); fi
export PATH="$ci_test_bin:$PATH"
[[ "$(command -v docker)" == "$ci_test_bin/docker" ]] || exit 99
bash "$CI_TEST_SCRIPT" publish
'''
            result=subprocess.run([BASH,'-c',harness],env=env,text=True,capture_output=True,timeout=30)
            self.assertNotEqual(result.returncode,99,result.stderr)
            return result,log.read_text().splitlines() if log.exists() else []

    def test_wrong_event_ref_owner_or_sha_stops_before_docker(self):
        for setting in ({'GITHUB_ACTIONS':'false'},{'GITHUB_EVENT_NAME':'pull_request'},{'GITHUB_REF':'refs/heads/feature/task-api'},
                        {'GITHUB_REPOSITORY':'another-user/project'},{'GITHUB_SHA':'invalid'},{'GHCR_TOKEN':''}):
            with self.subTest(setting=setting):
                result,calls=self.execute(**setting)
                self.assertEqual(result.returncode,3)
                self.assertEqual(calls,[])

    def test_publish_uses_password_stdin_and_reports_verified_registry_digest(self):
        result,calls=self.execute()
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertTrue(any('login ghcr.io --username nasserrahmati1355 --password-stdin'==x for x in calls))
        self.assertNotIn('synthetic-test-token',' '.join(calls)+result.stdout+result.stderr)
        self.assertIn('ghcr.io/nasserrahmati1355/rahmati-task-api@sha256:'+'a'*64,result.stdout)
        self.assertEqual(calls[-1],'logout ghcr.io')

    def test_failed_push_logs_out_and_preserves_failure_code(self):
        result,calls=self.execute(CI_TEST_PUSH_RC='7')
        self.assertEqual(result.returncode,7)
        self.assertEqual(calls[-1],'logout ghcr.io')

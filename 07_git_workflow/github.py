#!/usr/bin/env python3
"""Use the student's GitHub account in an isolated CLI/Git session."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import tarfile
import tempfile
import urllib.request

ROOT=Path(__file__).resolve().parents[1]
OWNER='nasserrahmati1355'
OWNER_ID=46401681


def digest(path):
    result=hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''): result.update(block)
    return result.hexdigest()


def install_cli(root=ROOT):
    directory=root/'07_git_workflow'
    lock=json.loads((directory/'gh-cli-lock.json').read_text())
    cache=directory/'.tools'
    if not cache.resolve().is_relative_to(root.resolve()):
        raise ValueError('CLI cache must remain inside this project')
    cache.mkdir(exist_ok=True,mode=0o700)
    binary=cache/'gh'
    if binary.is_file() and not binary.is_symlink() and digest(binary)==lock['binary_sha256']:
        binary.chmod(0o700)
        return binary
    archive=directory/'vendor'/lock['archive']
    if not archive.exists():
        if not lock['url'].startswith('https://github.com/cli/cli/releases/download/'):
            raise ValueError('CLI source must be the official GitHub release')
        archive.parent.mkdir(exist_ok=True,mode=0o700)
        descriptor,temporary=tempfile.mkstemp(prefix='gh-download-',dir=archive.parent)
        try:
            with os.fdopen(descriptor,'wb') as stream,urllib.request.urlopen(lock['url'],timeout=60) as response:
                for block in iter(lambda:response.read(1024*1024),b''): stream.write(block)
            if digest(Path(temporary))!=lock['sha256']:
                raise ValueError('Downloaded CLI archive failed SHA256 validation')
            os.replace(temporary,archive)
        finally:
            Path(temporary).unlink(missing_ok=True)
    if digest(archive)!=lock['sha256']:
        raise ValueError('Bundled GitHub CLI archive failed SHA256 validation')
    with tarfile.open(archive,'r:gz') as source:
        member=source.getmember(lock['member'])
        if not member.isfile() or member.size>150*1024*1024:
            raise ValueError('Unexpected CLI archive member')
        content=source.extractfile(member).read()
    if hashlib.sha256(content).hexdigest()!=lock['binary_sha256'] or not content.startswith(b'\x7fELF'):
        raise ValueError('CLI binary failed validation')
    descriptor,temporary=tempfile.mkstemp(prefix='gh-',dir=cache)
    try:
        with os.fdopen(descriptor,'wb') as stream: stream.write(content)
        Path(temporary).chmod(0o700)
        os.replace(temporary,binary)
    finally:
        Path(temporary).unlink(missing_ok=True)
    return binary


def isolated_environment(binary,home=None,source=None):
    home=Path.home() if home is None else home
    env=dict(os.environ if source is None else source)
    for key in ('GH_TOKEN','GITHUB_TOKEN','GH_ENTERPRISE_TOKEN','GITHUB_ENTERPRISE_TOKEN'):
        env.pop(key,None)
    directory=home/'.config/rahmati-devops-final/gh'
    directory.mkdir(parents=True,exist_ok=True,mode=0o700)
    directory.chmod(0o700)
    env['GH_CONFIG_DIR']=str(directory)
    # Any Git credential setup performed by login stays in this private config,
    # rather than modifying the user's normal global Git configuration.
    env['GIT_CONFIG_GLOBAL']=str(directory/'gitconfig')
    env['GH_HOST']='github.com'
    env['GH_REPO']=OWNER+'/devops-final-project'
    env.pop('GH_PROMPT_DISABLED',None)
    env['PATH']=str(binary.parent)+os.pathsep+env.get('PATH','')
    return env


def require_account(binary,env,runner=subprocess.run):
    result=runner([str(binary),'api','--hostname','github.com','user','--jq','{login: .login, id: .id}'],
                  env=env,text=True,stdout=subprocess.PIPE,check=True)
    account=json.loads(result.stdout)
    if account.get('login','').lower()!=OWNER or account.get('id')!=OWNER_ID:
        raise ValueError('Authenticated account is %s; log in as %s before repository work' % (account.get('login','unknown'),OWNER))
    return account['login']


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=('login','status','shell'))
    args=parser.parse_args()
    if platform.system()!='Linux' or platform.machine() not in ('x86_64','amd64'):
        raise SystemExit('Run as naser on the Linux amd64 AlmaLinux controller')
    if os.geteuid()==0:
        raise SystemExit('Run without sudo so GitHub credentials belong to your normal account')
    binary=install_cli()
    env=isolated_environment(binary)
    if args.mode=='login':
        print('Authorize GitHub CLI in your browser using account '+OWNER+'.',flush=True)
        subprocess.run([str(binary),'auth','login','--hostname','github.com','--git-protocol','https',
                        '--web','--scopes','workflow'],env=env,check=True)
    login=require_account(binary,env)
    print('Verified GitHub account: '+login,flush=True)
    if args.mode=='shell':
        print('Project GitHub shell: account/config isolated; exit returns to your normal shell.',flush=True)
        raise SystemExit(subprocess.run(['/bin/bash','--noprofile','--norc'],cwd=ROOT,env=env).returncode)


if __name__=='__main__':
    try:
        main()
    except (OSError,ValueError,subprocess.CalledProcessError) as error:
        raise SystemExit(str(error))

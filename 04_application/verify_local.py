#!/usr/bin/env python3
"""Build and verify the local Docker image without registry pushes or node changes."""
import json
import os
from pathlib import Path
import platform
import re
import secrets
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent
VERSION = '0.8.0'
BASE = 'docker.io/library/python@sha256:4a68d3169325c47e1bafbb86425220f03fbdff6f079a419e8d39407183288217'
IMAGE = 'rahmati-task-api:' + VERSION
TEST_IMAGE = 'rahmati-task-api:test-' + VERSION


def request(base, method, path, expected, token='', body=None):
    headers = {'Content-Type':'application/json'}
    if token:
        headers['X-API-Key'] = token
    payload = None if body is None else json.dumps(body).encode()
    query = urllib.request.Request(base + path, data=payload, headers=headers, method=method)
    try:
        response = urllib.request.urlopen(query, timeout=5)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        content = response.read()
        status = response.status
    if status != expected:
        # Deliberately exclude request headers and response bodies from failures.
        raise RuntimeError('%s %s returned %s, expected %s' % (method, path, status, expected))
    return content


def verify_http(base, token):
    health = json.loads(request(base, 'GET', '/health', 200))
    if health != {'status':'ok', 'version':VERSION}:
        raise RuntimeError('Unexpected image health/version')
    request(base, 'GET', '/readyz', 200)
    info = json.loads(request(base, 'GET', '/info', 200))
    if info['environment'] != 'test' or not info['writes_enabled']:
        raise RuntimeError('Container environment/secret configuration was not applied')
    request(base, 'POST', '/tasks', 401, body={'title':'Blocked'})
    created = json.loads(request(base, 'POST', '/tasks', 201, token, {'title':'Course demo'}))
    url = '/tasks/' + created['id']
    request(base, 'GET', url, 200)
    updated = json.loads(request(base, 'PATCH', url, 200, token, {'completed':True}))
    if not updated['completed']:
        raise RuntimeError('Task update was not saved')
    metrics = request(base, 'GET', '/metrics', 200).decode()
    if 'rahmati_tasks{state="completed"} 1.0' not in metrics or token in metrics:
        raise RuntimeError('Task metrics are missing or disclose the write credential')
    request(base, 'DELETE', url, 204, token)
    request(base, 'GET', url, 404)
    if json.loads(request(base, 'GET', '/tasks', 200))['count'] != 0:
        raise RuntimeError('Task cleanup did not leave empty state')
    return ['health/version', 'readiness', 'environment configuration', 'unauthorized write rejected',
            'create/get/update/delete task', 'Prometheus task metrics', 'deleted task returns 404']


def main():
    if platform.system() != 'Linux' or platform.machine() not in ('x86_64','amd64'):
        raise SystemExit('Run on the Linux amd64 AlmaLinux controller')
    os.chdir(ROOT)
    docker = ['docker'] if os.geteuid() == 0 else ['sudo','docker']
    if os.geteuid() != 0:
        subprocess.run(['sudo','-v'], check=True)

    def run(*args, capture=False):
        result = subprocess.run(docker + list(args), check=True, text=True,
                                stdout=subprocess.PIPE if capture else None)
        return result.stdout.strip() if capture else ''

    run('image','inspect',BASE,'--format','{{.Id}}',capture=True)
    print('Building the offline test image...', flush=True)
    run('build','--pull=false','--network=none','--target','test','--tag',TEST_IMAGE,'.')
    print('Running API tests with no external network...', flush=True)
    restrictions = ['--read-only','--tmpfs','/tmp:rw,noexec,nosuid,size=16m',
                    '--cap-drop=ALL','--security-opt','no-new-privileges=true','--pids-limit','64']
    run('run','--rm','--network=none','--memory=256m','--cpus=1',*restrictions,TEST_IMAGE)
    print('Building the final runtime image...', flush=True)
    run('build','--pull=false','--network=none','--target','final','--tag',IMAGE,'.')
    image_id = run('image','inspect',IMAGE,'--format','{{.Id}}',capture=True)
    user = run('image','inspect',IMAGE,'--format','{{.Config.User}}',capture=True)
    if user != '10001:10001':
        raise RuntimeError('Image must run as UID/GID 10001')
    container_id = ''
    token = secrets.token_urlsafe(32)
    descriptor, env_path = tempfile.mkstemp(prefix='rahmati-api-',suffix='.env')
    os.chmod(env_path,0o600)
    try:
        with os.fdopen(descriptor,'w') as stream:
            stream.write('APP_ENV=test\nAPP_MESSAGE=Local container verification\nAPP_API_TOKEN='+token+'\n')
        container_id = run('run','--detach','--memory=128m','--cpus=0.5',*restrictions,
                           '--publish','127.0.0.1::8080','--env-file',env_path,
                           '--label','rahmati.devops.purpose=local-verification',IMAGE,capture=True)
        if not re.fullmatch(r'[a-f0-9]{64}',container_id):
            container_id = ''
            raise RuntimeError('Docker did not return a valid container ID')
        binding = run('port',container_id,'8080/tcp',capture=True)
        if not re.fullmatch(r'127[.]0[.]0[.]1:[0-9]+',binding):
            raise RuntimeError('Expected an exclusive loopback port binding')
        base = 'http://' + binding
        deadline = time.monotonic() + 30
        while True:
            try:
                request(base,'GET','/health',200)
                break
            except (OSError,RuntimeError):
                if time.monotonic() >= deadline:
                    raise RuntimeError('Local container did not become healthy within 30 seconds') from None
                time.sleep(0.5)
        checks = verify_http(base,token)
        while run('inspect',container_id,'--format','{{.State.Health.Status}}',capture=True) != 'healthy':
            if time.monotonic() >= deadline:
                raise RuntimeError('Docker HEALTHCHECK did not become healthy')
            time.sleep(1)
        checks.append('Docker HEALTHCHECK healthy')
    finally:
        try:
            if container_id:
                # Delete only the exact container created and returned by this run.
                subprocess.run(docker+['rm','--force',container_id],check=True,stdout=subprocess.DEVNULL)
        finally:
            Path(env_path).unlink(missing_ok=True)
    directory = ROOT/'artifacts'
    directory.mkdir(exist_ok=True,mode=0o700)
    evidence = {'timestamp_utc':datetime.now(timezone.utc).isoformat(), 'image':IMAGE,'image_id':image_id,
                'base':BASE,'runtime_user':user,'checks':checks,'test_container_removed':True,
                'scope':'AlmaLinux local Docker only; Kubernetes/registry/HTTPS not yet tested'}
    output = directory/'local-check.json'
    output.write_text(json.dumps(evidence,indent=2)+'\n')
    output.chmod(0o600)
    print('Local Docker checks passed. Temporary container and API key file removed.')
    print('Image ready:',IMAGE)
    print('Evidence:',output)


if __name__ == '__main__':
    main()

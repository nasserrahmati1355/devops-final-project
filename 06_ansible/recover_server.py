"""GET-only cloud validation and local archive of the rejected old-name VM request.

The alphanumeric SSH alias must already reference the original public key.
No VM, SSH key, network or firewall is created by this helper.
"""
import argparse
import getpass
import importlib.util
import json
import os
from pathlib import Path
import time

ROOT = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('arvan_infra', ROOT / 'library/arvan_infra.py')
infra = importlib.util.module_from_spec(spec)
spec.loader.exec_module(infra)
OLD_NAMES = ['rahmati-k8s-master-01', 'rahmati-k8s-worker-01']
NEW_NAMES = ['rahmatik8smaster01', 'rahmatik8sworker01']


def migrated_config(config):
    result = dict(config)
    infra.require(config.get('server_names') in (OLD_NAMES, NEW_NAMES), 'Unexpected previous server names.')
    infra.require(config.get('ssh_key_name') in ('devops-final-project', 'devopsfinalproject'), 'Unexpected previous SSH alias.')
    result.update(server_names=NEW_NAMES, ssh_key_name='devopsfinalproject')
    return result


def recover(engine):
    # Preserve the known rejection before GET preflight: a missing new SSH alias
    # can itself produce an HTTP error and replace last-api-error.json.
    saved = engine.state_dir / 'server-name-validation-rejection.json'
    source = saved if saved.is_file() else engine.state_dir / 'last-api-error.json'
    error = json.loads(source.read_text())
    errors = (error.get('details') or {}).get('errors') or []
    infra.require(error.get('method') == 'POST' and error.get('path') == '/v3/servers'
                  and error.get('http_status') == 422 and len(errors) == 2
                  and all(isinstance(e, dict) and e.get('reason') == 'VALIDATION_ALPHA_NUM' for e in errors)
                  and {e.get('field') for e in errors} == {'name', 'sshKeyName'},
                  'Only the recorded server name/sshKeyName alphanumeric rejection can be recovered.')
    if not saved.exists():
        fd = os.open(str(saved), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w') as stream:
            json.dump(error, stream, indent=2)
    # Validates both completed firewalls and the new alias's unchanged fingerprint.
    engine.plan()
    infra.require(engine.network is not None and all(f['existing'] and not f['missing'] for f in engine.firewalls.values()),
                  'The existing project network and completed firewalls must pass validation.')
    rows = engine.api.listing('/servers', legacy=True)
    infra.require(not any(r.get('name') in OLD_NAMES + NEW_NAMES for r in rows),
                  'A server with an old or new project name exists. No journal archived; inspect it before proceeding.')
    files = list(engine.state_dir.glob('pending-*.json'))
    infra.require(len(files) == 1, 'Expected exactly one pending old Master server request.')
    label = 'server:' + OLD_NAMES[0]
    pending = engine.pending_path(label)
    infra.require(files[0] == pending, 'Unexpected pending request identity.')
    old_config = dict(engine.config, server_names=OLD_NAMES, ssh_key_name='devops-final-project')
    expected = infra.server_payload(old_config, 'master', engine.network['id'], engine.firewalls['master']['name'])
    # The historical 0.3.8 payload included tags; keep its exact migration identity.
    expected['tags'] = ['rahmati-devops-final-project', 'master']
    record = json.loads(pending.read_text())
    infra.require(record.get('operation') == label and record.get('phase') == 'request_started'
                  and record.get('payload') == expected, 'Pending request does not match the rejected old-name Master payload.')
    archive = engine.state_dir / 'rejected-server-names'
    archive.mkdir(exist_ok=True, mode=0o700)
    os.chmod(archive, 0o700)
    pending.rename(archive / (pending.stem + '-' + str(time.time_ns()) + '.json'))
    return dict(result='Old-name rejected request archived; no cloud POST or resource change. Run a new plan for alphanumeric server names and key alias.')


def main():
    import fcntl
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--previous-http-422', action='store_true', required=True)
    parser.parse_args()
    state = ROOT / 'artifacts/infrastructure/state'
    try:
        old = json.loads((ROOT / 'artifacts/infrastructure/plan.json').read_text())['plan']['config']
        config = migrated_config(old)
        key = getpass.getpass('Arvan API key: ')
        with (state / 'operation.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            engine = infra.Provisioner(infra.API(key, state), config, state)
            print(json.dumps(recover(engine), indent=2))
    except infra.InfraError as error:
        raise SystemExit(str(error)) from None
    except (OSError, ValueError, KeyError, TypeError):
        raise SystemExit('Unexpected state or response; keep journals. No automatic retry.') from None


if __name__ == '__main__':
    main()

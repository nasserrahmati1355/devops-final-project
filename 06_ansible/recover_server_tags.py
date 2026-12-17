"""GET-only cloud verification and local archive of the known rejected tags request.

No POST or cloud changes. Keep the journal for every unrelated/uncertain failure.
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


def recover(engine):
    snapshot = engine.state_dir / 'server-tags-validation-rejection.json'
    source = snapshot if snapshot.is_file() else engine.state_dir / 'last-api-error.json'
    error = json.loads(source.read_text())
    errors = (error.get('details') or {}).get('errors') or []
    infra.require(error.get('method') == 'POST' and error.get('path') == '/v3/servers'
                  and error.get('http_status') == 422 and len(errors) == 1
                  and isinstance(errors[0], dict) and errors[0].get('field') == 'tags'
                  and errors[0].get('reason') == 'The tag name is invalid.',
                  'Recovery requires the recorded HTTP 422 invalid-tag rejection, not a timeout or other error.')
    if not snapshot.exists():
        fd = os.open(str(snapshot), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w') as stream:
            json.dump(error, stream, indent=2)
    engine.plan()
    infra.require(engine.network is not None and all(f['existing'] and not f['missing'] for f in engine.firewalls.values()),
                  'Existing network and both completed firewalls must pass verification.')
    names = engine.config['server_names'] + ['rahmati-k8s-master-01', 'rahmati-k8s-worker-01']
    rows = engine.api.listing('/servers', legacy=True)
    infra.require(not any(row.get('name') in names for row in rows),
                  'A project server already exists. Keep the journal and inspect the resource; no recovery performed.')
    files = list(engine.state_dir.glob('pending-*.json'))
    label = 'server:' + engine.config['server_names'][0]
    pending = engine.pending_path(label)
    infra.require(len(files) == 1 and files[0] == pending, 'Expected exactly one pending current-name Master server request.')
    record = json.loads(pending.read_text())
    expected = infra.server_payload(engine.config, 'master', engine.network['id'], engine.firewalls['master']['name'])
    expected['tags'] = ['rahmati-devops-final-project', 'master']
    infra.require(record.get('operation') == label and record.get('phase') == 'request_started'
                  and record.get('payload') == expected,
                  'Pending payload differs from the known tag-rejected Master request; no journal changed.')
    archive = engine.state_dir / 'rejected-server-tags'
    archive.mkdir(exist_ok=True, mode=0o700)
    os.chmod(archive, 0o700)
    pending.rename(archive / (pending.stem + '-' + str(time.time_ns()) + '.json'))
    return dict(result='Tag-rejected request archived after fresh GET checks. No cloud changes or POST requests. Run a new plan before apply.')


def main():
    import fcntl
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--previous-http-422', action='store_true', required=True)
    parser.parse_args()
    state = ROOT / 'artifacts/infrastructure/state'
    try:
        config = json.loads((ROOT / 'artifacts/infrastructure/plan.json').read_text())['plan']['config']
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

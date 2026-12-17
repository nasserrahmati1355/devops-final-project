"""GET-only cloud validation and local archive of the specific FW_NOTFOUND rejection.

No VM or firewall creation; no fallback to Default or to an unfiltered VM.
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
    snapshot = engine.state_dir / 'server-firewall-validation-rejection.json'
    source = snapshot if snapshot.is_file() else engine.state_dir / 'last-api-error.json'
    error = json.loads(source.read_text())
    errors = (error.get('details') or {}).get('errors') or []
    infra.require(error.get('method') == 'POST' and error.get('path') == '/v3/servers'
                  and error.get('http_status') == 404 and len(errors) == 1
                  and isinstance(errors[0], dict) and errors[0].get('reason') == 'FW_NOTFOUND',
                  'Recovery requires the recorded POST /v3/servers HTTP404 FW_NOTFOUND, not an uncertain request.')
    if not snapshot.exists():
        fd = os.open(str(snapshot), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w') as stream:
            json.dump(error, stream, indent=2)
    engine.plan()
    infra.require(engine.network is not None and all(f['existing'] and not f['missing'] for f in engine.firewalls.values()),
                  'Existing project network and completed firewalls must pass verification.')
    infra.require(not any(engine.servers.values()), 'A project VM exists; keep the journal and inspect it.')
    files = list(engine.state_dir.glob('pending-*.json'))
    label = 'server:' + engine.config['server_names'][0]
    pending = engine.pending_path(label)
    infra.require(len(files) == 1 and files[0] == pending, 'Expected exactly one pending Master request.')
    record = json.loads(pending.read_text())
    old = infra.server_payload(engine.config, 'master', engine.network['id'], engine.firewalls['master']['name'])
    infra.require(record.get('operation') == label and record.get('phase') == 'request_started'
                  and record.get('payload') == old,
                  'Pending request is not the exact tag-free request with display-name firewall reference.')
    archive = engine.state_dir / 'rejected-server-firewall'
    archive.mkdir(exist_ok=True, mode=0o700)
    os.chmod(archive, 0o700)
    pending.rename(archive / (pending.stem + '-' + str(time.time_ns()) + '.json'))
    return dict(result='FW_NOTFOUND request archived after verifying firewall IDs and absence of VMs. No cloud changes. Run a new plan before apply.')


def main():
    import fcntl
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--previous-http-404', action='store_true', required=True)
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

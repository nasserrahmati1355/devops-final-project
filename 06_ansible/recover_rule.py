"""Read-only cloud check and local journal recovery for the known ANY-port 422.

No resource creation, rule submission or cloud modification is performed.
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
    engine.plan()
    files = list(engine.state_dir.glob('pending-*.json'))
    infra.require(len(files) == 1, 'Expected exactly one pending rule request; no journal changed.')
    pending = files[0]
    record = json.loads(pending.read_text())
    firewall = engine.firewalls['master']
    infra.require(firewall['existing'] is not None, 'Verified Master firewall is required.')
    corrected = infra.rule('INGRESS', 'ANY', engine.config['private_cidr'])
    old = {k: v for k, v in corrected.items() if k not in ('portMin', 'portMax')}
    label = 'rule:' + firewall['name'] + ':' + infra.digest(old)
    infra.require(record.get('operation') == label and record.get('payload') == old
                  and record.get('phase') == 'request_started',
                  'Pending request does not match the known rejected ANY rule without ports.')
    infra.require(pending == engine.pending_path(label), 'Unexpected pending filename.')
    error = json.loads((engine.state_dir / 'last-api-error.json').read_text())
    errors = (error.get('details') or {}).get('errors') or []
    infra.require(error.get('http_status') == 422 and error.get('method') == 'POST'
                  and error.get('path') == '/v3/firewalls/' + firewall['existing']['id'] + '/rules',
                  'The error record must match HTTP 422 for this firewall.')
    infra.require(len(errors) == 2 and all(isinstance(e, dict) and e.get('reason') == 'VALIDATION_MIN'
                  and (e.get('params') or {}).get('required') == ['0'] for e in errors)
                  and {e.get('field') for e in errors} == {'portMin', 'portMax'},
                  'Only the recorded missing-zero-ports validation failure may be recovered.')
    archive = engine.state_dir / 'rejected-http422'
    archive.mkdir(exist_ok=True, mode=0o700)
    os.chmod(archive, 0o700)
    pending.rename(archive / (pending.stem + '-' + str(time.time_ns()) + '.json'))
    return dict(result='Rejected rule journal archived. No cloud mutations or POST requests. Run a new plan before apply.')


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
        raise SystemExit('Unexpected state or response; no automatic recovery. Keep all journals.') from None


if __name__ == '__main__':
    main()

"""Single-network recovery for the user-confirmed HTTP 400 from release 0.3.0.

No mutations unless --previous-http-400 is explicitly supplied. No POST retries.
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
    # Fresh GET checks include price/key and a complete AZ-scoped network list.
    engine.plan()
    if engine.network is not None:
        return dict(result='Project network already exists and passed checks; no POST sent.', network_id=engine.network['id'])
    infra.require(not any(engine.servers.values()), 'A project VM already exists; stop and review resources.')
    infra.require(not any(f['existing'] for f in engine.firewalls.values()),
                  'Project firewall already exists; this helper is only for the initial network failure.')
    label = 'network:' + engine.config['network_name']
    pending = engine.pending_path(label)
    infra.require(pending.is_file(), 'Expected original pending network journal not found.')
    records = list(engine.state_dir.glob('pending-*.json'))
    infra.require(records == [pending], 'Other pending requests exist; no recovery mutation allowed.')
    record = json.loads(pending.read_text())
    corrected = infra.network_payload(engine.config)
    expected = {key: value for key, value in corrected.items() if key != 'dhcpRange'}
    infra.require(record.get('operation') == label and record.get('phase') == 'request_started'
                  and record.get('payload') == expected,
                  'Journal does not match the original rejected 0.3.0 network request.')
    error_path = engine.state_dir / 'last-api-error.json'
    infra.require(error_path.is_file(), 'Recorded allocation-pool error is required for this recovery.')
    error = json.loads(error_path.read_text())
    reasons = (error.get('details') or {}).get('errors') or []
    infra.require(error.get('http_status') == 400 and error.get('method') == 'POST'
                  and error.get('path') == '/v3/networks'
                  and any(isinstance(item, dict) and item.get('reason') == 'NET_ALLOCATION_POOL_REQUIRED' for item in reasons),
                  'Recovery is limited to the recorded NET_ALLOCATION_POOL_REQUIRED rejection.')
    archived = engine.state_dir / 'rejected-http400'
    archived.mkdir(mode=0o700, exist_ok=True)
    os.chmod(archived, 0o700)
    # Archive rather than delete the rejected request. Unique filename prevents overwrites.
    target = archived / (pending.stem + '-' + str(time.time_ns()) + '.json')
    pending.rename(target)
    engine.create(label, '/networks', corrected)
    engine.inspect_network()
    infra.require(engine.network is not None, 'Network accepted but not yet visible; retain journal and inspect panel. No retry.')
    engine.reconcile(label)
    return dict(result='Only the project network was created and checked. No firewall or VM POST sent.',
                network_id=engine.network['id'])


def main():
    import fcntl
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--previous-http-400', action='store_true', required=True,
                        help='Confirms the previous 0.3.0 attempt received HTTP 400, not timeout.')
    parser.parse_args()
    state = ROOT / 'artifacts/infrastructure/state'
    started = time.time()
    try:
        config = json.loads((ROOT / 'artifacts/infrastructure/plan.json').read_text())['plan']['config']
        key = getpass.getpass('Arvan API key: ')
        with (state / 'operation.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            engine = infra.Provisioner(infra.API(key, state), config, state)
            result = recover(engine)
            print(json.dumps(result, indent=2))
    except infra.InfraError as error:
        print(str(error))
        error_file = state / 'last-api-error.json'
        if error_file.is_file() and error_file.stat().st_mtime >= started:
            print(error_file.read_text())
        raise SystemExit(1)
    except (OSError, ValueError, KeyError, TypeError):
        raise SystemExit('Local state or unexpected API schema error; no automatic retry. Keep all journals.') from None


if __name__ == '__main__':
    main()

"""Explicit one-attempt replay of only the uncertain Master private TCP rule.

Keeps the original journal as unconfirmed, never calls a VM/network create API.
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


def retry_once(engine):
    engine.plan()
    infra.require(all(engine.servers.values()), 'Both existing VMs must pass verification; no VM creation is allowed here.')
    firewall = engine.firewalls['master']
    infra.require(firewall['existing'] is not None, 'Verified Master firewall is required.')
    wanted = [r for r in infra.desired_rules(engine.config, 'master')
              if r['protocol'] == 'TCP' and r['remoteIp'] == engine.config['private_cidr']
              and r.get('portMin') == 1 and r.get('portMax') == 65535]
    infra.require(len(wanted) == 1, 'Expected exactly one scoped private TCP rule.')
    payload = wanted[0]
    label = 'rule:' + firewall['name'] + ':' + infra.digest(payload)
    pending = engine.pending_path(label)
    files = list(engine.state_dir.glob('pending-*.json'))
    infra.require(len(files) == 1 and files[0] == pending, 'Expected exactly the uncertain Master private TCP journal.')
    record = json.loads(pending.read_text())
    infra.require(record.get('operation') == label and record.get('payload') == payload
                  and record.get('phase') == 'request_started' and not record.get('id'),
                  'Journal does not match the uncertain private TCP request; no replay allowed.')
    endpoint = '/firewalls/' + firewall['existing']['id']

    def matches():
        detail = infra.data(engine.api.request('GET', infra.V3 + endpoint), dict)
        rules = detail.get('rules')
        infra.require(isinstance(rules, list), 'Unknown rule response; no replay allowed.')
        return [r for r in rules if infra.rule_key(r) == infra.rule_key(payload)]

    # Independent, fresh rule read after full preflight, immediately before replay.
    found = matches()
    archive = engine.state_dir / 'unconfirmed-private-rule-attempts'
    archive.mkdir(exist_ok=True, mode=0o700)
    os.chmod(archive, 0o700)
    pending.rename(archive / (pending.stem + '-' + str(time.time_ns()) + '.json'))
    if found:
        return dict(result='Exact rule verified; original journal preserved, no POST sent.', matching_rule_count=len(found))
    # This is an explicit at-most-one replay, not proof that the first attempt failed.
    # A delayed first attempt can still produce a duplicate identical rule. The
    # source, protocol and ports are identical to the already reviewed desired policy.
    try:
        engine.create(label, endpoint + '/rules', payload)
    except infra.InfraError:
        found = matches()
        if not found:
            raise
    else:
        for attempt in range(6):
            found = matches()
            if found:
                break
            if attempt < 5:
                time.sleep(2)
    infra.require(bool(found), 'Rule still unconfirmed; retain new pending journal. Do not replay again without review.')
    engine.reconcile(label)
    return dict(result='Exact private TCP rule verified after one replay; no VM/network operations.', matching_rule_count=len(found))


def main():
    import fcntl
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--retry-unconfirmed-rule', action='store_true', required=True,
                        help='Explicitly permits one same-policy replay after fresh absence checks; duplicates remain possible.')
    parser.parse_args()
    state = ROOT / 'artifacts/infrastructure/state'
    try:
        config = json.loads((ROOT / 'artifacts/infrastructure/plan.json').read_text())['plan']['config']
        key = getpass.getpass('Arvan API key: ')
        with (state / 'operation.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            engine = infra.Provisioner(infra.API(key, state), config, state)
            print(json.dumps(retry_once(engine), indent=2))
    except infra.InfraError as error:
        raise SystemExit(str(error)) from None
    except (OSError, ValueError, KeyError, TypeError):
        raise SystemExit('Unexpected state or response; keep journals. No automatic POST replay.') from None


if __name__ == '__main__':
    main()

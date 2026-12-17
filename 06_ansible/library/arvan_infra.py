#!/usr/bin/python
"""Small project-specific Ansible module; all transport uses verified HTTPS.

GET paths are intentionally split between working v1 and v3 surfaces.
No deletion, resizing, credential changes, or POST retries are implemented.
"""
import base64
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import time
import urllib.error
import urllib.parse
import urllib.request

V3 = 'https://ecc.ir-central1.arvanapis.ir/v3'
V1 = 'https://napi.arvancloud.ir/ecc/v1/regions/ir-thr-ba1'
ZONE = 'ir-thr-ba1'
MARKER = 'managed-by:rahmati-devops-final-project'


class InfraError(Exception):
    pass


def require(condition, message):
    if not condition:
        raise InfraError(message)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def data(response, kind):
    require(isinstance(response, dict) and isinstance(response.get('data'), kind),
            'Unexpected API envelope; expected data:' + kind.__name__ + '. No empty inventory inferred.')
    return response['data']


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class API:
    def __init__(self, key, error_dir=None):
        self.key = re.sub(r'(?i)^apikey\s+', '', key.strip())
        require(bool(self.key), 'ARVAN_API_KEY is required.')
        self.error_dir = Path(error_dir) if error_dir else None
        self.opener = urllib.request.build_opener(NoRedirect())

    def save_error(self, error, method, url):
        if self.error_dir is None:
            return ''
        raw = error.read(65536)
        try:
            envelope = json.loads(raw)
        except (ValueError, UnicodeDecodeError):
            envelope = {'response_format': 'non-JSON; body suppressed'}
        def clean(value, depth=0):
            if depth > 5:
                return '[depth limit]'
            if isinstance(value, dict):
                result = {}
                for key, item in list(value.items())[:40]:
                    field = str(key).replace(self.key, '[redacted]')[:200]
                    if re.search(r'password|secret|token|authorization|api.?key|public.?key|private.?key', str(key), re.I):
                        result[field] = '[redacted]'
                    else:
                        result[field] = clean(item, depth + 1)
                return result
            if isinstance(value, list):
                return [clean(item, depth + 1) for item in value[:40]]
            if isinstance(value, str):
                return value.replace(self.key, '[redacted]')[:2000]
            return value
        # Standard validation/error fields only; never copy resource data or headers.
        allowed = ('code', 'message', 'errors', 'error', 'detail', 'details', 'validationErrors', 'response_format')
        details = {key: clean(envelope[key]) for key in allowed if key in envelope} if isinstance(envelope, dict) else {'response_format': 'unexpected JSON error shape'}
        self.error_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        path = self.error_dir / 'last-api-error.json'
        fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        os.chmod(path, 0o600)
        with os.fdopen(fd, 'w') as stream:
            json.dump(dict(method=method, path=urllib.parse.urlsplit(url).path,
                           http_status=error.code, details=details), stream, indent=2)
        return ' Sanitized validation details saved to ' + str(path) + '.'

    def request(self, method, url, body=None):
        require(url.startswith(V3 + '/') or url.startswith(V1 + '/'), 'Unexpected API destination.')
        request = urllib.request.Request(url, method=method,
            headers={'Authorization': 'apikey ' + self.key, 'Accept': 'application/json',
                     'Content-Type': 'application/json'},
            data=None if body is None else json.dumps(body).encode())
        stage, status = 'connect', None
        try:
            with self.opener.open(request, timeout=30) as response:
                status = response.status
                require(response.status in ((200,) if method == 'GET' else (201, 202)),
                        'Unexpected API HTTP status.')
                stage = 'read_response'
                raw = response.read(16 * 1024 * 1024 + 1)
                require(len(raw) <= 16 * 1024 * 1024, 'API response too large.')
                stage = 'decode_json'
                return json.loads(raw)
        except urllib.error.HTTPError as error:
            note = self.save_error(error, method, url)
            raise InfraError('%s %s returned HTTP %s.%s' %
                             (method, urllib.parse.urlsplit(url).path, error.code, note)) from None
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as error:
            metadata = dict(method=method, path=urllib.parse.urlsplit(url).path,
                            stage=stage, http_status=status, exception_type=type(error).__name__,
                            cause_type=type(getattr(error, 'reason', error)).__name__)
            if self.error_dir is not None:
                self.error_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
                path = self.error_dir / 'last-transport-error.json'
                fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
                os.chmod(path, 0o600)
                with os.fdopen(fd, 'w') as stream:
                    json.dump(metadata, stream, indent=2)
            raise InfraError('%s failed at %s (%s, HTTP status %s). POST outcome may be unknown; keep the pending journal. No automatic POST retry.' %
                             (method, stage, metadata['exception_type'], status)) from None

    def listing(self, path, legacy=False):
        if legacy:
            response = self.request('GET', V1 + path)
            require(not (response.get('meta') or {}).get('pagination'), 'Unexpected v1 pagination.')
            return data(response, list)
        items, page, total = [], 1, None
        while page <= 1000:
            response = self.request('GET', V3 + path + '?page=%d&perPage=100' % page)
            rows = data(response, list)
            pagination = (response.get('meta') or {}).get('pagination') or {}
            require(all(isinstance(row, dict) for row in rows), 'Unexpected catalog row type.')
            items.extend(rows)
            if 'totalItems' in pagination:
                current_total = int(pagination['totalItems'])
                require(total is None or total == current_total, 'Catalog changed during pagination; rerun plan.')
                total = current_total
                if len(items) >= total:
                    require(len(items) == total, 'Catalog total mismatch.')
                    return items
                require(bool(rows), 'Catalog pagination ended before totalItems.')
            elif 'lastPage' in pagination:
                if page >= int(pagination['lastPage']):
                    return items
            elif not pagination and len(rows) < 100:
                return items
            else:
                raise InfraError('Cannot establish catalog completeness.')
            page += 1
        raise InfraError('Catalog page limit exceeded.')


def unique(rows, field, value):
    matches = [r for r in rows if r.get(field) == value]
    require(len(matches) <= 1, 'Duplicate resource identity for ' + str(value))
    return matches[0] if matches else None


def rule(direction, protocol, remote, port=None):
    result = dict(availabilityZone=ZONE, direction=direction, etherType='IPV4',
                  protocol=protocol, remoteIp=remote)
    if port is not None:
        result.update(portMin=port, portMax=port)
    elif protocol == 'ANY':
        result.update(portMin=0, portMax=0)
    return result


def rule_key(value):
    raw_protocol = value.get('protocol')
    protocol = 'ANY' if raw_protocol is None or raw_protocol == '' else str(raw_protocol).upper()
    # Live transport tests did not establish that provider protocol "0" permits
    # TCP/UDP. Do not equate it with ANY, including integer zero.
    protocol = {'ALL': 'ANY', '-1': 'ANY', '6': 'TCP', '17': 'UDP'}.get(protocol, protocol)
    version = str(value.get('etherType', value.get('version', ''))).upper()
    require(version in ('IPV4', 'IPV6'), 'Unknown firewall IP version.')
    remote = value.get('remoteIp', value.get('srcDest'))
    require(isinstance(remote, str), 'Unknown firewall source/destination field.')
    if remote == '':
        remote = '0.0.0.0/0' if version == 'IPV4' else '::/0'
    try:
        subnet = ipaddress.ip_network(remote, strict=False)
    except ValueError:
        raise InfraError('Unrecognized firewall source/destination address; no rules modified.') from None
    require(subnet.version == (4 if version == 'IPV4' else 6), 'Firewall address family differs from IP version.')
    remote = str(subnet)
    start = value.get('portMin', value.get('portStart'))
    end = value.get('portMax', value.get('portEnd'))
    if protocol == 'ANY':
        require(start in (None, 0, -1) and end in (None, 0, -1), 'Unexpected port restriction on ANY-protocol firewall rule.')
        start = end = None
    elif protocol in ('TCP', 'UDP') and start == 0 and end == 0:
        # Provider readback collapses a submitted full port range to 0/0.
        # TCP has been live-tested on ports 22 and 6443; UDP still needs a
        # separate transport check before cluster installation. This does not
        # equate IP protocol 0 with TCP/UDP or alter restricted-port rules.
        start, end = 1, 65535
    return (str(value.get('direction', value.get('type', ''))).upper(),
            version, protocol, remote, start, end)


def desired_rules(config, role):
    rules = [rule('EGRESS', 'ANY', '0.0.0.0/0')]
    for protocol in ('TCP', 'UDP'):
        private = rule('INGRESS', protocol, config['private_cidr'], 1)
        private['portMax'] = 65535
        rules.append(private)
    rules += [rule('INGRESS', 'TCP', cidr, 22) for cidr in config['admin_allowed_cidrs']]
    if role == 'master':
        rules += [rule('INGRESS', 'TCP', cidr, 6443) for cidr in config['admin_allowed_cidrs']]
    else:
        rules += [rule('INGRESS', 'TCP', '0.0.0.0/0', port) for port in (80, 443)]
    return rules


def network_payload(config):
    network = ipaddress.ip_network(config['private_cidr'], strict=True)
    start = ipaddress.ip_address(config.get('dhcp_start', str(network.network_address + 10)))
    end = ipaddress.ip_address(config.get('dhcp_end', str(network.network_address + 250)))
    require(start in network and end in network and network.network_address < start <= end < network.broadcast_address,
            'DHCP allocation range must be ordered host addresses within the private subnet.')
    # Official Arvan Terraform provider serializes each pool as start,end (newline for multiple pools).
    return dict(availabilityZone=ZONE, name=config['network_name'], description=MARKER,
                cidr=config['private_cidr'], dhcpEnabled=True, gatewayEnabled=False,
                dhcpRange=str(start) + ',' + str(end))


def select_image(rows, image_id):
    zone_rows = [r for r in rows if r.get('availabilityZone') == ZONE]
    image = unique(zone_rows, 'id', image_id)
    require(image is not None, 'Selected image ID %s not found in current Bamdad catalog (%d zone images, %d total). Rerun read-only plan; no replacement selected.' %
            (image_id, len(zone_rows), len(rows)))
    status = image.get('status')
    version = image.get('osVersion')
    require(isinstance(status, str) and status.strip().upper() == 'ACTIVE',
            'Selected image status is %r (%s), expected ACTIVE.' % (status, type(status).__name__))
    require(isinstance(version, (str, int, float)) and not isinstance(version, bool)
            and str(version).strip() == '24.04',
            'Selected image osVersion is %r (%s), expected 24.04.' % (version, type(version).__name__))
    return image


def validate_config(config):
    require(config.get('availability_zone') == ZONE, 'Only Bamdad is configured.')
    require(config.get('flavor_id') == 'eco-2-2-0', 'Unexpected flavor; review budget first.')
    require(config.get('disk_gib') == 30, 'Unexpected disk size.')
    require(config.get('image_id') == 'bffe688a-190b-41de-b038-dd9fe4f3270c', 'Unexpected image.')
    require(config.get('ssh_key_name') == 'devopsfinalproject', 'Expected alphanumeric SSH key alias devopsfinalproject.')
    require(re.fullmatch(r'SHA256:[A-Za-z0-9+/]{43}', config.get('ssh_fingerprint', '')) is not None,
            'An expected SHA256 SSH fingerprint is required.')
    require(config.get('network_name') == 'rahmati-devops-private', 'Unexpected network name.')
    require(config.get('server_names') == ['rahmatik8smaster01', 'rahmatik8sworker01'], 'Expected alphanumeric server names rahmatik8smaster01 and rahmatik8sworker01.')
    require(all(re.fullmatch(r'[A-Za-z0-9]+', name) for name in config['server_names'] + [config['ssh_key_name']]),
            'Server and SSH-key API names must contain only ASCII letters and digits.')
    network = ipaddress.ip_network(config['private_cidr'], strict=True)
    require(network.version == 4 and network.is_private and network.prefixlen == 24, 'Expected private IPv4 /24.')
    for reserved in ('10.244.0.0/16', '10.96.0.0/12'):
        require(not network.overlaps(ipaddress.ip_network(reserved)), 'Node subnet overlaps planned pod/service CIDR.')
    admins = config['admin_allowed_cidrs']
    require(isinstance(admins, list) and 1 <= len(admins) <= 16 and all(isinstance(cidr, str) for cidr in admins),
            'Expected between one and sixteen explicit admin IPv4 /32 addresses.')
    require(len(set(admins)) == len(admins), 'Duplicate admin IPv4 addresses are not allowed.')
    for cidr in admins:
        address = ipaddress.ip_network(cidr, strict=True)
        require(address.version == 4 and address.prefixlen == 32 and address.network_address.is_global,
                'Admin access must use public IPv4 /32 addresses.')
    require(isinstance(config.get('max_daily_compute_irr'), int) and config['max_daily_compute_irr'] > 0,
            'A daily compute budget cap is required.')
    network_payload(config)


def server_payload(config, role, network_id, firewall_name):
    return dict(availabilityZone=ZONE, name=config['server_names'][0 if role == 'master' else 1],
                flavorId=config['flavor_id'], imageId=config['image_id'], rootVolumeSizeGigaBytes=30,
                enableIpv4=True, enableIpv6=False, enableBackup=False, enableFailOver=False,
                sshKeyName=config['ssh_key_name'], networkIds=[network_id], firewallNames=[firewall_name])


class Provisioner:
    def __init__(self, api, config, state_dir):
        validate_config(config)
        self.api, self.config = api, config
        self.state_dir = Path(state_dir)
        self.actions = []
        self.network = None
        self.firewalls = {}
        self.servers = {}

    def inspect_network(self):
        config = self.config
        networks = self.api.listing('/networks', legacy=True)
        network = unique(networks, 'name', config['network_name'])
        if network:
            subnets = network.get('subnets')
            require(isinstance(subnets, list) and len(subnets) == 1, 'Unexpected private subnet count.')
            subnet = subnets[0]
            subnet_owner = (subnet.get('description') == MARKER
                            and subnet.get('name') == config['network_name']
                            and subnet.get('network_id', subnet.get('networkId')) == network.get('id'))
            require(network.get('description') == MARKER or subnet_owner,
                    'Existing network lacks project ownership marker on the network or its bound subnet.')
            require(subnet.get('cidr') == config['private_cidr'], 'Existing private subnet CIDR differs.')
            require(subnet.get('enable_dhcp', subnet.get('dhcp_enabled', subnet.get('dhcpEnabled'))) is True,
                    'Cannot verify DHCP is enabled on private network.')
            require(not subnet.get('gateway_ip', subnet.get('gatewayIp')), 'Private subnet must not install a default gateway.')
            pools = subnet.get('allocation_pool', subnet.get('allocation_pools', subnet.get('allocationPools')))
            start, end = network_payload(config)['dhcpRange'].split(',')
            require(isinstance(pools, list) and len(pools) == 1 and
                    pools[0].get('start') == start and pools[0].get('end') == end,
                    'Cannot verify the configured private DHCP allocation pool.')
            # v1 returns router:external=null on the verified project network.
            # Null means unspecified metadata, not a positive external flag. Only
            # allow it after the ownership/subnet/DHCP/pool/gateway checks above,
            # and require the provider to explicitly report an unshared network.
            require(network.get('shared') is False, 'Project network must explicitly report shared=false.')
            for field in ('router:external', 'route:external', 'isExternal'):
                value = network.get(field)
                require(value is None or value is False,
                        'Project network external flag %s is %r (%s); expected false or unspecified metadata on the verified private network.' %
                        (field, value, type(value).__name__))
        else:
            wanted = ipaddress.ip_network(config['private_cidr'])
            for existing in networks:
                for subnet in existing.get('subnets') or []:
                    cidr = subnet.get('cidr')
                    if cidr:
                        other = ipaddress.ip_network(cidr, strict=False)
                        require(other.version != 4 or not wanted.overlaps(other), 'Private subnet overlaps an existing network; review configuration.')
        self.network = network

    def inspect_firewall(self, role, rows):
        name = 'rahmati-devops-' + role
        firewall = unique([r for r in rows if r.get('availabilityZone') == ZONE], 'name', name)
        expected = desired_rules(self.config, role)
        if firewall:
            require(not firewall.get('default') and not firewall.get('readOnly'), 'Cannot manage default/read-only firewall.')
            detail = data(self.api.request('GET', V3 + '/firewalls/' + urllib.parse.quote(firewall['id'], safe='')), dict)
            rules = detail.get('rules')
            require(isinstance(rules, list), 'Missing firewall rule list.')
            actual = {rule_key(r) for r in rules}
            allowed = {rule_key(r) for r in expected}
            # The provider creates this IPv6 egress rule even with
            # createDefaultRules=false. Retain only this exact outbound baseline;
            # no IPv6 ingress is allowed and no additional IPv6 rule is created.
            allowed.add(('EGRESS', 'IPV6', 'ANY', '::/0', None, None))
            # Retain only the exact already-created legacy private protocol-0
            # rule. It does not satisfy either new explicit TCP/UDP requirement.
            # No new rule of this kind is created, and public protocol-0 ingress
            # remains unexpected. Cleanup may be performed after connectivity QA.
            allowed.add(('INGRESS', 'IPV4', '0', self.config['private_cidr'], 0, 0))
            require(actual <= allowed, 'Existing project firewall has unexpected rules; no automatic deletion or broadening.')
            missing = [r for r in expected if rule_key(r) not in actual]
        else:
            missing = expected
        self.firewalls[role] = dict(name=name, existing=firewall, missing=missing)

    def inspect_server(self, role, rows):
        config = self.config
        name = config['server_names'][0 if role == 'master' else 1]
        server = unique(rows, 'name', name)
        if server:
            require(server.get('flavor', {}).get('id') == config['flavor_id'], 'Existing server flavor differs or is unknown.')
            require(server.get('image', {}).get('id') == config['image_id'], 'Existing server image differs or is unknown.')
            require(server.get('key_name') == config['ssh_key_name'], 'Existing server SSH key differs.')
            require(self.network is not None, 'Existing server found without project private network.')
            networks = server.get('networks')
            require(isinstance(networks, list) and
                    (self.network['id'] in networks or config['network_name'] in networks),
                    'Cannot verify existing server private network.')
            groups = server.get('security_groups')
            require(isinstance(groups, list) and len(groups) > 0 and all(isinstance(g, dict) for g in groups),
                    'Existing server firewall attachment shape/count differs.')
            expected_id = self.firewalls[role]['existing']['id']
            # v1 duplicates the same group in both list and detail responses.
            # Validate every entry: repeated expected IDs are harmless, but one
            # additional/wrong group must still stop the run.
            for group in groups:
                if group.get('id'):
                    require(group['id'] == expected_id, 'Existing server firewall ID differs.')
                else:
                    require(group.get('name') in (expected_id, self.firewalls[role]['name']),
                            'Existing server firewall attachment differs.')
            require(server.get('status') == 'ACTIVE' and not server.get('task_state'),
                    'Existing server is not idle ACTIVE; inspect cloud panel before rerun.')
        self.servers[role] = server

    def firewall_reference(self, role):
        firewall = self.firewalls[role]
        require(firewall['existing'] is not None, 'Verified existing firewall is required before VM creation.')
        identifier = firewall['existing']['id']
        legacy = unique(self.api.listing('/securities', legacy=True), 'id', identifier)
        require(legacy is not None and legacy.get('name') == firewall['name']
                and legacy.get('default') is False and legacy.get('readonly') is False,
                'Firewall ID/name could not be matched across the AZ-scoped security-group API.')
        return identifier

    def plan(self):
        config = self.config
        zones = self.api.listing('/availability-zones')
        zone = unique(zones, 'code', ZONE)
        require(zone is not None and zone.get('state') == 'UP' and zone.get('region') == 'ir-central1', 'Bamdad is not UP in the expected region.')
        flavors = [r for r in self.api.listing('/flavors') if r.get('availabilityZone') == ZONE]
        flavor = unique(flavors, 'id', config['flavor_id'])
        require(flavor is not None and flavor.get('cpuCores') == 2 and flavor.get('memoryMegaBytes') == 2048
                and flavor.get('diskGigaBytes') == 30, 'Selected flavor resources changed/unavailable.')
        price = flavor.get('pricePerDay')
        require(isinstance(price, (int, float)) and not isinstance(price, bool) and price > 0, 'Missing valid daily compute price.')
        daily = price * 2
        require(daily <= config['max_daily_compute_irr'], 'Daily compute price exceeds the configured cap.')
        image = select_image(self.api.listing('/images'), config['image_id'])
        require(int(image.get('minDiskGigaBytes', 0)) <= 30 and int(image.get('minRamMegaBytes', 0)) <= 2048, 'Image requirements exceed flavor.')
        key = data(self.api.request('GET', V1 + '/ssh-keys/' + config['ssh_key_name']), dict)
        require(key.get('name') == config['ssh_key_name'], 'SSH key lookup mismatch.')
        public_key = key.get('public_key', key.get('publicKey', ''))
        try:
            fingerprint = 'SHA256:' + base64.b64encode(hashlib.sha256(base64.b64decode(public_key.split()[1], validate=True)).digest()).decode().rstrip('=')
        except (ValueError, IndexError, AttributeError):
            raise InfraError('Cannot verify the registered SSH public key.') from None
        require(fingerprint == config['ssh_fingerprint'], 'Registered SSH public key fingerprint differs.')
        self.inspect_network()
        firewalls = self.api.listing('/firewalls')
        servers = self.api.listing('/servers', legacy=True)
        require(all(isinstance(r, dict) for r in servers), 'Invalid server list rows.')
        require(not any(r.get('name') in ('rahmati-k8s-master-01', 'rahmati-k8s-worker-01') for r in servers),
                'A server with the previous project name exists. Stop and inspect it; no new-name replacement is created.')
        for role in ('master', 'worker'):
            self.inspect_firewall(role, firewalls)
            if self.firewalls[role]['existing']:
                self.firewall_reference(role)
            self.inspect_server(role, servers)
        operations = []
        if not self.network:
            operations.append('create private network ' + config['network_name'])
        for role in ('master', 'worker'):
            firewall = self.firewalls[role]
            if not firewall['existing']:
                operations.append('create firewall ' + firewall['name'])
            if firewall['missing']:
                operations.append('add %d firewall rules to %s' % (len(firewall['missing']), firewall['name']))
            if not self.servers[role]:
                operations.append('create server ' + config['server_names'][0 if role == 'master' else 1])
        plan = dict(config=config, request_format='private-tcp-udp-v2', server_request_format='no-inline-tags-firewall-ids-v2', daily_compute_irr=daily, daily_compute_toman=daily / 10,
                    extras='Public IPv4, traffic, tax, storage/network charges are excluded; verify panel billing.',
                    operations=operations,
                    existing_network_id=(self.network or {}).get('id'),
                    existing_server_ids={r: (s or {}).get('id') for r, s in self.servers.items()},
                    existing_firewall_ids={r: (f['existing'] or {}).get('id') for r, f in self.firewalls.items()})
        return dict(plan=plan, plan_sha256=digest(plan), needs_changes=bool(operations))

    def pending_path(self, label):
        return self.state_dir / ('pending-' + hashlib.sha256(label.encode()).hexdigest()[:20] + '.json')

    def reconcile(self, label):
        self.pending_path(label).unlink(missing_ok=True)

    def create(self, label, path, payload):
        pending = self.pending_path(label)
        require(not pending.exists(), 'Unresolved request for %s. Inspect the cloud resource and journal before retry; no duplicate POST sent.' % label)
        fd = os.open(str(pending), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w') as stream:
            json.dump(dict(operation=label, payload=payload, phase='request_started'), stream)
            stream.flush()
            os.fsync(stream.fileno())
        self.actions.append(label + ' (submitted; verify outcome if failure)')
        response = self.api.request('POST', V3 + path, payload)
        receipt = response.get('data') if isinstance(response, dict) else None
        # A successful receipt does not imply the asynchronous resource is ready.
        with pending.open('w') as stream:
            json.dump(dict(operation=label, payload=payload, phase='response_received',
                           id=receipt.get('id') if isinstance(receipt, dict) else None), stream)
        return response

    def apply(self, approved):
        inspected = self.plan()
        require(bool(approved) and approved == inspected['plan_sha256'], 'Plan changed or approval hash missing. Run plan again and review it.')
        # Payload changes must never silently bypass an older pending request's
        # digest-based identity. Require a verified existing rule or explicit recovery.
        for pending in self.state_dir.glob('pending-*.json'):
            record = json.loads(pending.read_text())
            operation = record.get('operation', '')
            if operation.startswith('server:'):
                verified = any(server is not None and operation == 'server:' + server['name']
                               for server in self.servers.values())
                require(verified, 'Unresolved server request remains. Use the recovery helper matching the recorded rejection (recover_server.py for names, recover_server_tags.py for tags). No POST sent.')
                self.reconcile(operation)
                continue
            if not operation.startswith('rule:'):
                continue
            verified = False
            for role, firewall in self.firewalls.items():
                payload = record.get('payload')
                if operation.startswith('rule:' + firewall['name'] + ':') and isinstance(payload, dict):
                    expected = {rule_key(r) for r in desired_rules(self.config, role)}
                    missing = {rule_key(r) for r in firewall['missing']}
                    verified = rule_key(payload) in expected and rule_key(payload) not in missing
            require(verified, 'Unresolved rule request remains. For the recorded HTTP 422 missing-zero-ports rejection, run recover_rule.py first. No POST sent.')
            self.reconcile(operation)
        config = self.config
        label = 'network:' + config['network_name']
        if not self.network:
            self.create(label, '/networks', network_payload(config))
            self.inspect_network()
            require(self.network is not None, 'Network accepted but not yet visible. Rerun plan after checking the pending journal.')
        self.reconcile(label)
        for role in ('master', 'worker'):
            firewall = self.firewalls[role]
            label = 'firewall:' + firewall['name']
            if not firewall['existing']:
                self.create(label, '/firewalls', dict(availabilityZone=ZONE, name=firewall['name'], createDefaultRules=False))
                self.inspect_firewall(role, self.api.listing('/firewalls'))
                firewall = self.firewalls[role]
                require(firewall['existing'] is not None, 'Firewall accepted but not visible. Inspect pending journal.')
            self.reconcile(label)
            for body in firewall['missing']:
                label = 'rule:' + firewall['name'] + ':' + digest(body)
                self.create(label, '/firewalls/' + firewall['existing']['id'] + '/rules', body)
                detail = data(self.api.request('GET', V3 + '/firewalls/' + firewall['existing']['id']), dict)
                require(rule_key(body) in {rule_key(r) for r in detail.get('rules', [])}, 'Firewall rule not visible after creation; inspect pending journal.')
                self.reconcile(label)
            # Re-read all rules; reject extra or missing rules before creating a VM.
            self.inspect_firewall(role, self.api.listing('/firewalls'))
            require(not self.firewalls[role]['missing'], 'Firewall incomplete; no VM creation.')
            for body in desired_rules(config, role):
                self.reconcile('rule:' + firewall['name'] + ':' + digest(body))
        for role in ('master', 'worker'):
            name = config['server_names'][0 if role == 'master' else 1]
            label = 'server:' + name
            self.inspect_server(role, self.api.listing('/servers', legacy=True))
            if self.servers[role]:
                self.reconcile(label)
                continue
            body = server_payload(config, role, self.network['id'], self.firewall_reference(role))
            self.create(label, '/servers', body)
            # Never poll with POST. Wait for asynchronous creation with read-only GETs.
            for attempt in range(60):
                rows = self.api.listing('/servers', legacy=True)
                candidate = unique(rows, 'name', name)
                if candidate and candidate.get('status') == 'ERROR':
                    raise InfraError('Server entered ERROR. Inspect panel; no replacement or deletion attempted.')
                if candidate and candidate.get('status') == 'ACTIVE' and not candidate.get('task_state'):
                    self.inspect_server(role, rows)
                    break
                time.sleep(5)
            require(self.servers[role] is not None, 'Server creation not confirmed within five minutes. Inspect panel and pending journal; no POST retry.')
            self.reconcile(label)
        result = self.plan()
        require(not result['needs_changes'], 'Final readback found missing resources/rules.')
        summary = []
        for role, server in self.servers.items():
            # Never return the full v1 server object: it may contain a password.
            addresses = []
            for entries in (server.get('addresses') or {}).values():
                for entry in entries:
                    address = entry.get('addr')
                    try:
                        parsed = ipaddress.ip_address(address)
                        if parsed.version == 4:
                            addresses.append(dict(ip=address, public=parsed.is_global))
                    except ValueError:
                        pass
            require(any(a['public'] for a in addresses), 'No public IPv4 found on a created VM; inspect panel networking. No replacement attempted.')
            require(any(ipaddress.ip_address(a['ip']) in ipaddress.ip_network(config['private_cidr']) for a in addresses),
                    'No IPv4 in the project private subnet found on a VM; inspect panel networking. No replacement attempted.')
            summary.append(dict(role=role, name=server['name'], id=server['id'], addresses=addresses))
        return dict(changed=bool(self.actions), actions=self.actions, servers=summary,
                    network_id=self.network['id'], message='Cloud resources verified. Kubernetes is not installed; SSH and private connectivity still require verification.')


class AccessUpdater(Provisioner):
    """Add admin ingress rules to fully verified existing resources only."""

    def admin_keys(self, role):
        return {rule_key(body) for body in desired_rules(self.config, role)
                if body['direction'] == 'INGRESS' and body['protocol'] == 'TCP'
                and body['remoteIp'] in self.config['admin_allowed_cidrs']
                and body.get('portMin') == body.get('portMax')
                and body.get('portMin') in ((22, 6443) if role == 'master' else (22,))}

    def plan(self):
        # Catalog availability/prices describe NEW VM offers, not the identity
        # or ownership of the running resources this access-only path updates.
        self.inspect_network()
        require(self.network is not None, 'Access-only mode requires the existing project network; no creation allowed.')
        firewalls = self.api.listing('/firewalls')
        servers = self.api.listing('/servers', legacy=True)
        require(all(isinstance(row, dict) for row in servers), 'Invalid server list rows.')
        for role in ('master', 'worker'):
            self.inspect_firewall(role, firewalls)
            firewall = self.firewalls[role]
            require(firewall['existing'] is not None, 'Access-only mode requires both existing project firewalls.')
            self.firewall_reference(role)
            self.inspect_server(role, servers)
            require(self.servers[role] is not None, 'Access-only mode requires both existing project servers.')
            require(all(rule_key(body) in self.admin_keys(role) for body in firewall['missing']),
                    'A non-admin baseline rule is missing; access-only mode cannot repair private/public/egress policy drift.')
        operations = ['add %d firewall rules to %s' % (len(firewall['missing']), firewall['name'])
                      for firewall in self.firewalls.values() if firewall['missing']]
        plan = dict(scope='existing-admin-access-v1', config=self.config,
                    daily_compute_irr=None, daily_compute_toman=None,
                    extras='Existing admin access rules only. No VM/network/storage creation and no new compute quote.',
                    operations=operations, existing_network_id=self.network['id'],
                    rule_additions=[dict(role=role, firewall_id=firewall['existing']['id'], request=body)
                                    for role, firewall in self.firewalls.items() for body in firewall['missing']],
                    existing_server_ids={role: server['id'] for role, server in self.servers.items()},
                    existing_firewall_ids={role: firewall['existing']['id'] for role, firewall in self.firewalls.items()})
        return dict(plan=plan, plan_sha256=digest(plan), needs_changes=bool(operations))

    def create(self, label, path, payload):
        # Independent mutation guard: even an accidental call from future code
        # cannot create VMs/networks/firewalls or widen other policy here.
        for role, firewall in self.firewalls.items():
            if firewall['existing'] and path == '/firewalls/' + firewall['existing']['id'] + '/rules':
                require(any(payload == body for body in desired_rules(self.config, role)
                            if rule_key(body) in self.admin_keys(role)),
                        'Access-only mutation must be an exact approved admin ingress request.')
                require(label == 'rule:' + firewall['name'] + ':' + digest(payload), 'Access rule journal identity mismatch.')
                return super().create(label, path, payload)
        raise InfraError('Access-only mode forbids this mutation path.')

    def apply(self, approved):
        inspected = self.plan()
        require(bool(approved) and approved == inspected['plan_sha256'], 'Access plan changed or hash missing. Run plan-access again.')
        for pending in self.state_dir.glob('pending-*.json'):
            record = json.loads(pending.read_text()); verified = False
            for role, firewall in self.firewalls.items():
                payload = record.get('payload')
                operation = record.get('operation', '')
                if isinstance(payload, dict) and operation == 'rule:' + firewall['name'] + ':' + digest(payload):
                    verified = (rule_key(payload) in self.admin_keys(role)
                                and rule_key(payload) not in {rule_key(r) for r in firewall['missing']})
                    if verified: break
            require(verified, 'Unresolved cloud journal remains; inspect it before retrying access changes. No POST replay allowed.')
            self.reconcile(record['operation'])
        for role in ('master', 'worker'):
            firewall = self.firewalls[role]
            for body in firewall['missing']:
                label = 'rule:' + firewall['name'] + ':' + digest(body)
                path = '/firewalls/' + firewall['existing']['id'] + '/rules'
                self.create(label, path, body)
                detail = data(self.api.request('GET', V3 + '/firewalls/' + firewall['existing']['id']), dict)
                require(rule_key(body) in {rule_key(r) for r in detail.get('rules', [])},
                        'Admin rule is not yet visible; retain the pending journal and inspect before retry.')
                self.reconcile(label)
        result = self.plan()
        require(not result['needs_changes'], 'Final readback found missing admin access rules.')
        summary = []
        for role, server in self.servers.items():
            addresses = []
            for entries in (server.get('addresses') or {}).values():
                for entry in entries:
                    try: address = ipaddress.ip_address(entry.get('addr'))
                    except ValueError: continue
                    if address.version == 4: addresses.append(dict(ip=str(address), public=address.is_global))
            summary.append(dict(role=role, name=server['name'], id=server['id'], addresses=addresses))
        return dict(changed=bool(self.actions), actions=self.actions, servers=summary, network_id=self.network['id'],
                    message='Admin rules verified through cloud API. Test SSH from the new connection; guest/cluster state was not inspected.')


def main():
    from ansible.module_utils.basic import AnsibleModule
    import fcntl
    module = AnsibleModule(argument_spec=dict(
        api_key=dict(type='str', required=True, no_log=True), config=dict(type='dict', required=True),
        mode=dict(type='str', choices=['plan', 'apply'], default='plan'),
        access_only=dict(type='bool', default=False),
        approved_plan_sha256=dict(type='str', default=''), state_dir=dict(type='path', required=True)),
        supports_check_mode=True)
    engine = None
    try:
        state = Path(module.params['state_dir'])
        state.mkdir(parents=True, exist_ok=True, mode=0o700)
        os.chmod(state, 0o700)
        with (state / 'operation.lock').open('a') as lock:
            os.chmod(lock.name, 0o600)
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise InfraError('Another infrastructure run is in progress.') from None
            engine_type = AccessUpdater if module.params['access_only'] else Provisioner
            engine = engine_type(API(module.params['api_key'], state), module.params['config'], state)
            if module.check_mode or module.params['mode'] == 'plan':
                result = engine.plan()
                result['pending_requests'] = len(list(state.glob('pending-*.json')))
                module.exit_json(changed=False, **result)
            result = engine.apply(module.params['approved_plan_sha256'])
            module.exit_json(**result)
    except (InfraError, ValueError, KeyError, TypeError, OSError) as error:
        # Only known InfraError text is returned; raw exception text may contain account data.
        message = str(error) if isinstance(error, InfraError) else 'Unexpected API schema or local state error. No automatic recovery or POST retry; inspect configuration/state.'
        module.fail_json(msg=message, changed=bool(engine and engine.actions),
                         actions=engine.actions if engine else [])


if __name__ == '__main__':
    main()

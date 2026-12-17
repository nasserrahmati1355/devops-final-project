"""Read-only server API diagnostics. Prints structure only, never response values."""
import getpass
import json
import re
import urllib.error
import urllib.request

URLS = (
    ('v3_without_pagination', 'https://ecc.ir-central1.arvanapis.ir/v3/servers'),
    ('v3_with_pagination', 'https://ecc.ir-central1.arvanapis.ir/v3/servers?page=1&perPage=100'),
    ('v1_bamdad', 'https://napi.arvancloud.ir/ecc/v1/regions/ir-thr-ba1/servers'),
)

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def structure(value):
    result = {'type': type(value).__name__}
    if isinstance(value, (dict, list)):
        result['length'] = len(value)
    if isinstance(value, dict):
        # Only standard envelope fields are identified; arbitrary account values/keys are omitted.
        result['known_fields'] = {
            key: structure(value[key])
            for key in ('data', 'servers', 'results', 'items', 'meta', 'pagination', 'code', 'message', 'errors', 'error')
            if key in value
        }
    return result

def main():
    key = re.sub(r'(?i)^apikey\s+', '', getpass.getpass('Arvan API key: ').strip())
    if not key:
        raise SystemExit('Empty API key; no requests sent.')
    opener = urllib.request.build_opener(NoRedirect())
    for label, url in URLS:
        request = urllib.request.Request(url, headers={'Authorization': 'apikey ' + key, 'Accept': 'application/json'})
        try:
            with opener.open(request, timeout=30) as response:
                body = response.read(4 * 1024 * 1024 + 1)
                result = {'route': label, 'http_status': response.status}
                if len(body) > 4 * 1024 * 1024:
                    result['result'] = 'response_too_large'
                else:
                    try:
                        result['structure'] = structure(json.loads(body))
                    except (ValueError, UnicodeDecodeError):
                        result['result'] = 'non_json_response'
        except urllib.error.HTTPError as error:
            result = {'route': label, 'http_status': error.code}
        except (urllib.error.URLError, TimeoutError, OSError):
            result = {'route': label, 'result': 'transport_error'}
        print(json.dumps(result, sort_keys=True))

if __name__ == '__main__':
    main()

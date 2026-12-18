#!/usr/bin/env python3
import argparse
import importlib.util
import json
from pathlib import Path
import ssl
import urllib.error
import urllib.request


def verify(certificate):
    source = Path(__file__).resolve().parents[1] / "05_reverse_proxy" / "verify_https.py"
    spec = importlib.util.spec_from_file_location("public_app", source)
    app = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(app)
    checks = app.verify("95.38.177.1", certificate)
    context = ssl.create_default_context(cafile=str(certificate))
    base = "https://95.38.177.1/grafana"
    with urllib.request.urlopen(base + "/api/health", context=context, timeout=10) as response:
        app.require(json.load(response).get("database") == "ok", "Public Grafana health failed")
    with urllib.request.urlopen(base + "/login", context=context, timeout=10) as response:
        app.require(response.status == 200 and b"grafana" in response.read(1_048_576).lower(), "Grafana login page missing")
    try:
        with urllib.request.urlopen(base + "/api/search", context=context, timeout=10) as response:
            raise ValueError("Unauthenticated dashboard access was unexpectedly allowed")
    except urllib.error.HTTPError as error:
        app.require(error.code == 401, "Grafana did not reject anonymous API access")
    return {"application_https": checks, "grafana_https": "passed", "anonymous_api_access": "rejected",
            "grafana_url": base + "/"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--certificate", required=True, type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(verify(args.certificate), sort_keys=True))
    except (OSError, ValueError) as exc:
        raise SystemExit("Public monitoring verification failed: " + str(exc))

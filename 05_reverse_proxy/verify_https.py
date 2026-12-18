#!/usr/bin/env python3
"""Verify public HTTP redirect and trusted HTTPS from outside the cloud VMs."""
import argparse
from datetime import datetime, timezone
import hashlib
import http.client
import json
from pathlib import Path
import ssl
from urllib.parse import urlsplit


def require(value, message):
    if not value:
        raise ValueError(message)


def verify(host, certificate, http_port=80, https_port=443):
    context = ssl.create_default_context(cafile=str(certificate))
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    expected = hashlib.sha256(ssl.PEM_cert_to_DER_cert(Path(certificate).read_text())).hexdigest()

    def request(path):
        connection = http.client.HTTPSConnection(host, https_port, context=context, timeout=10)
        try:
            connection.connect()
            require(hashlib.sha256(connection.sock.getpeercert(binary_form=True)).hexdigest() == expected,
                    "Server certificate differs from the exported project certificate")
            connection.request("GET", path)
            response = connection.getresponse()
            body = response.read(1_048_577)
            require(response.status == 200 and len(body) <= 1_048_576, "HTTPS check failed for " + path)
            return body
        finally:
            connection.close()

    require(json.loads(request("/health")) == {"status": "ok", "version": "0.8.0"}, "Wrong health/version response")
    info = json.loads(request("/info"))
    require(info.get("name") == "rahmati-task-api" and info.get("environment") == "prod" and
            info.get("message") == "Rahmati task API - production" and info.get("writes_enabled") is True,
            "Public endpoint is not the expected prod application")
    require(json.loads(request("/readyz")).get("status") == "ready", "Application is not ready")
    require(isinstance(json.loads(request("/tasks")).get("items"), list), "Tasks endpoint failed")
    require(b"rahmati_http_requests_total" in request("/metrics"), "Public application metrics are absent")
    redirect = http.client.HTTPConnection(host, http_port, timeout=10)
    try:
        redirect.request("GET", "/health")
        response = redirect.getresponse()
        location = urlsplit(response.getheader("Location", ""))
        require(response.status in (301, 308) and location.scheme == "https" and
                location.hostname == host and (location.port or 443) == https_port and location.path == "/health",
                "HTTP does not permanently redirect to the public HTTPS health endpoint")
        response.read(4096)
    finally:
        redirect.close()
    return {"timestamp_utc": datetime.now(timezone.utc).isoformat(), "public_url": "https://" + host,
            "environment": "prod", "certificate_sha256": expected,
            "certificate_and_ip_validation": "passed", "http_to_https_redirect": "passed",
            "health": "passed", "readiness": "passed", "info": "passed", "tasks": "passed", "metrics": "passed"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="95.38.177.1")
    parser.add_argument("--certificate", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(verify(args.host, args.certificate), sort_keys=True))
    except (OSError, ValueError, http.client.HTTPException) as exc:
        raise SystemExit("Public HTTPS verification failed: " + str(exc))

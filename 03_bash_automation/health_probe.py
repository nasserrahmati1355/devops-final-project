#!/usr/bin/env python3
"""Read-only health probes used by the Bash entry point; stdlib only."""
import argparse
import hashlib
import http.client
import json
from pathlib import Path
import re
import ssl
import subprocess
from urllib.parse import urlsplit

PROJECT = "rahmati-devops-final-project"
NAMESPACE = "rahmati-app-prod"
IMAGE = "ghcr.io/nasserrahmati1355/rahmati-task-api@sha256:6540caf9ee9b678ff4adff0466b1dcfdbe0a2912a44206d038cb7ad76c46e6e5"


def require(value, message):
    if not value:
        raise ValueError(message)


def path_valid(path):
    return re.fullmatch(r"/[A-Za-z0-9/_-]*", path) is not None and len(path) <= 160


def url_valid(url):
    parsed = urlsplit(url)
    require(parsed.scheme == "https" and parsed.hostname and not parsed.username and not parsed.password and
            not parsed.query and not parsed.fragment and path_valid(parsed.path or "/"),
            "Use an HTTPS URL without user information, query or fragment")
    _ = parsed.port
    return parsed


def command(arguments):
    result = subprocess.run(arguments, text=True, capture_output=True, timeout=25)
    if result.returncode:
        raise ValueError("Kubernetes health command failed: " + result.stderr.strip()[:300])
    return result.stdout


def kube(*arguments):
    return command(["kubectl", "--kubeconfig=/etc/kubernetes/admin.conf", *arguments])


def internal(path):
    require(path_valid(path), "Invalid internal probe path")
    marker = json.loads(Path("/etc/kubernetes/rahmati-bootstrap.json").read_text())
    require(marker.get("project") == PROJECT and marker.get("node_name") == "rahmatik8smaster01" and
            marker.get("endpoint") == "10.20.30.100:6443", "Unexpected Master ownership")
    deployment = json.loads(kube("get", "deployment", "task-api", "-n", NAMESPACE, "-o", "json"))
    metadata = deployment.get("metadata", {})
    require(metadata.get("labels", {}).get("app.kubernetes.io/part-of") == PROJECT and
            metadata.get("annotations", {}).get("meta.helm.sh/release-name") == "rahmati-task-api" and
            metadata["annotations"].get("meta.helm.sh/release-namespace") == NAMESPACE,
            "Application deployment ownership differs")
    require(deployment.get("status", {}).get("readyReplicas") == 1, "Prod deployment is not ready")
    pods = json.loads(kube("get", "pods", "-n", NAMESPACE, "-l", "app.kubernetes.io/instance=rahmati-task-api", "-o", "json"))["items"]
    pods = [p for p in pods if not p.get("metadata", {}).get("deletionTimestamp")]
    require(len(pods) == 1, "Expected one active prod Pod")
    pod = pods[0]
    require(pod["spec"].get("nodeName") == "rahmatik8sworker01" and
            pod["spec"]["containers"][0].get("image") == IMAGE and
            any(c.get("type") == "Ready" and c.get("status") == "True" for c in pod.get("status", {}).get("conditions", [])),
            "Prod Pod placement, image or readiness differs")
    code = ('import json,sys,urllib.request; '
            'r=urllib.request.urlopen("http://127.0.0.1:8080"+sys.argv[1],timeout=5); '
            'value=json.load(r); assert r.status==200 and value=={"status":"ok","version":"0.8.0"}; '
            'print(json.dumps(value))')
    health = json.loads(kube("exec", "-n", NAMESPACE, pod["metadata"]["name"], "--", "python", "-c", code, path))
    require(health == {"status": "ok", "version": "0.8.0"}, "Unexpected in-Pod health response")
    return {"status": "ok", "version": "0.8.0", "namespace": NAMESPACE,
            "node": "rahmatik8sworker01", "pod": pod["metadata"]["name"], "path": path}


def external(url, certificate):
    parsed = url_valid(url)
    context = ssl.create_default_context(cafile=str(certificate))
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    expected = hashlib.sha256(ssl.PEM_cert_to_DER_cert(Path(certificate).read_text())).hexdigest()
    connection = http.client.HTTPSConnection(parsed.hostname, parsed.port or 443, context=context, timeout=15)
    try:
        connection.connect()
        require(hashlib.sha256(connection.sock.getpeercert(binary_form=True)).hexdigest() == expected,
                "Public certificate differs from the trusted project certificate")
        connection.request("GET", parsed.path or "/")
        response = connection.getresponse()
        raw = response.read(131073)
        require(response.status == 200, "External HTTPS returned HTTP " + str(response.status))
        require(len(raw) <= 131072 and json.loads(raw) == {"status": "ok", "version": "0.8.0"},
                "Unexpected external health response")
    finally:
        connection.close()
    return {"status": "ok", "version": "0.8.0", "url": url, "certificate_sha256": expected}


def validate_internal(path):
    value = json.loads(Path(path).read_text())
    require(value.get("status") == "ok" and value.get("version") == "0.8.0" and
            value.get("namespace") == NAMESPACE and value.get("node") == "rahmatik8sworker01" and
            value.get("pod"), "Unexpected internal probe result")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["internal", "external", "validate-url", "validate-internal"])
    parser.add_argument("value")
    parser.add_argument("certificate", nargs="?")
    args = parser.parse_args()
    try:
        if args.mode == "internal":
            print(json.dumps(internal(args.value), sort_keys=True))
        elif args.mode == "external":
            require(args.certificate, "Public certificate file is required")
            print(json.dumps(external(args.value, args.certificate), sort_keys=True))
        elif args.mode == "validate-url":
            url_valid(args.value)
        else:
            validate_internal(args.value)
    except (ValueError, KeyError, OSError, subprocess.SubprocessError, http.client.HTTPException) as exc:
        parser.exit(2 if args.mode == "validate-url" else 1, "Health probe failed: " + str(exc) + "\n")

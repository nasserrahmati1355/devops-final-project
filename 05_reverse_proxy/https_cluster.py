#!/usr/bin/env python3
"""Run only on the owned Master. Never emit private keys or Secret bodies."""
import base64
import hashlib
import json
import os
from pathlib import Path
import ssl
import subprocess
import sys

PROJECT = "rahmati-devops-final-project"
NAMESPACE = "rahmati-app-prod"
RELEASE = "rahmati-ingress"
PUBLIC_IP = "95.38.177.1"
WORKER = "rahmatik8sworker01"
IMAGE = "docker.io/library/traefik@sha256:dc8d40892232d26d94ef3548e9d72df94ef693bbd06503e02dd0bdc422672074"
APP_IMAGE = "ghcr.io/nasserrahmati1355/rahmati-task-api@sha256:6540caf9ee9b678ff4adff0466b1dcfdbe0a2912a44206d038cb7ad76c46e6e5"
HELM = "/opt/rahmati-devops/helm/v4.3.3/helm"
HELM_SHA256 = "aa3a2a5e06dce2711845f61255956373a7360ab3ce4f961e164d15d4e5485d5a"
ROOT = Path("/opt/rahmati-devops/https/0.11.0")
TLS = Path("/etc/rahmati-devops/tls")
APP_ROOT = Path("/opt/rahmati-devops/application/0.10.0")
TLS_NAME = "rahmati-task-api-tls"
SCOPED = [("deployment", RELEASE), ("serviceaccount", RELEASE), ("role", RELEASE),
          ("rolebinding", RELEASE), ("configmap", RELEASE)]
CLUSTER = [("ingressclass", "rahmati-traefik"), ("clusterrole", RELEASE), ("clusterrolebinding", RELEASE)]
ACTIONS = []


def require(value, message):
    if not value:
        raise ValueError(message)


def run(arguments, body=None, sensitive=False):
    result = subprocess.run([str(a) for a in arguments], input=body, text=True,
                            capture_output=True, timeout=220)
    if result.returncode:
        detail = "details suppressed" if sensitive else result.stderr.strip()[:700]
        raise RuntimeError("Command failed: " + Path(str(arguments[0])).name + ": " + detail)
    return result.stdout


def kube(*arguments, body=None, sensitive=False):
    return run(["kubectl", "--kubeconfig=/etc/kubernetes/admin.conf", *arguments], body, sensitive)


def get(kind, name, scoped=True):
    args = ["get", kind, name, "--ignore-not-found", "-o", "json"]
    if scoped:
        args += ["--namespace", NAMESPACE]
    text = kube(*args)
    value = json.loads(text) if text.strip() else {}
    require(isinstance(value, dict), "Unexpected Kubernetes response")
    return value


def owned(value, release=RELEASE, scoped=True):
    if not value:
        return True
    metadata = value.get("metadata", {})
    annotations = metadata.get("annotations", {})
    return (metadata.get("labels", {}).get("app.kubernetes.io/part-of") == PROJECT and
            metadata.get("labels", {}).get("app.kubernetes.io/managed-by") == "Helm" and
            annotations.get("meta.helm.sh/release-name") == release and
            annotations.get("meta.helm.sh/release-namespace") == NAMESPACE and
            (metadata.get("namespace") == NAMESPACE if scoped else not metadata.get("namespace")))


def ports_unclaimed(pods):
    for pod in pods.get("items", []):
        spec = pod.get("spec", {})
        if spec.get("nodeName") != WORKER or pod.get("status", {}).get("phase") in ("Succeeded", "Failed"):
            continue
        claims = any(p.get("hostPort") in (80, 443) and p.get("protocol", "TCP") == "TCP"
                     for c in spec.get("containers", []) for p in c.get("ports", []))
        if claims:
            metadata = pod.get("metadata", {})
            require(metadata.get("namespace") == NAMESPACE and
                    metadata.get("labels", {}).get("app.kubernetes.io/instance") == RELEASE and
                    metadata.get("labels", {}).get("app.kubernetes.io/part-of") == PROJECT,
                    "A foreign Pod claims Worker TCP80/443; inspect without deleting it")


def app_values_valid(values):
    return (values.get("app", {}).get("environment") == "prod" and
            values.get("image", {}).get("repository", "") + "@" + values.get("image", {}).get("digest", "") == APP_IMAGE and
            values.get("replicaCount") == 1 and values.get("workerHostname") == WORKER and
            values.get("auth", {}).get("existingSecret") == "task-api-credentials")


def certificate_arguments(directory, openssl="openssl", public_ip=PUBLIC_IP):
    return [openssl, "req", "-x509", "-newkey", "rsa:2048", "-sha256", "-nodes", "-days", "90",
            "-subj", "/CN=" + public_ip, "-addext", "subjectAltName=IP:" + public_ip,
            "-addext", "basicConstraints=critical,CA:FALSE", "-addext", "extendedKeyUsage=serverAuth",
            "-addext", "keyUsage=critical,digitalSignature,keyEncipherment",
            "-keyout", str(directory / "server.key"), "-out", str(directory / "server.crt")]


def ensure_certificate(mode, directory=TLS):
    marker = directory / "owner.json"
    expected = {"project": PROJECT, "purpose": "worker-public-https", "public_ip": PUBLIC_IP}
    if directory.exists():
        require(marker.exists() and json.loads(marker.read_text()) == expected, "TLS directory ownership differs")
    else:
        require(mode == "install", "TLS files missing; install is required")
        directory.mkdir(parents=True, mode=0o700)
        marker.write_text(json.dumps(expected))
        marker.chmod(0o600)
    key, cert = directory / "server.key", directory / "server.crt"
    require(key.exists() == cert.exists(), "Incomplete TLS pair; inspect the directory before retrying")
    created = False
    if not cert.exists():
        require(mode == "install", "TLS certificate is absent")
        run(certificate_arguments(directory), sensitive=True)
        key.chmod(0o600)
        cert.chmod(0o644)
        created = True
    match = run(["openssl", "x509", "-in", cert, "-checkip", PUBLIC_IP, "-noout"])
    require("does match certificate" in match, "Certificate IP subjectAltName differs")
    run(["openssl", "x509", "-in", cert, "-checkend", "86400", "-noout"])
    public_key = run(["openssl", "pkey", "-in", key, "-pubout"], sensitive=True)
    cert_key = run(["openssl", "x509", "-in", cert, "-pubkey", "-noout"])
    require(public_key.strip() == cert_key.strip(), "TLS certificate/key pair differs")
    return key, cert, created


def tls_secret_valid(secret, key, cert):
    metadata = secret.get("metadata", {})
    return (metadata.get("name") == TLS_NAME and metadata.get("namespace") == NAMESPACE and
            metadata.get("labels", {}).get("app.kubernetes.io/part-of") == PROJECT and
            metadata.get("labels", {}).get("app.kubernetes.io/managed-by") == "Ansible" and
            secret.get("type") == "kubernetes.io/tls" and secret.get("immutable") is True and
            secret.get("data", {}).get("tls.crt") == base64.b64encode(cert.read_bytes()).decode() and
            secret.get("data", {}).get("tls.key") == base64.b64encode(key.read_bytes()).decode())


def verify_master():
    marker = json.loads(Path("/etc/kubernetes/rahmati-bootstrap.json").read_text())
    require(marker.get("project") == PROJECT and marker.get("node_name") == "rahmatik8smaster01" and
            marker.get("endpoint") == "10.20.30.100:6443", "Unexpected cluster ownership")
    require(hashlib.sha256(Path(HELM).read_bytes()).hexdigest() == HELM_SHA256, "Unexpected Helm binary")


def manage(mode):
    require(mode in ("install", "check"), "Mode must be install or check")
    os.environ["KUBECONFIG"] = "/etc/kubernetes/admin.conf"
    os.environ["HELM_DRIVER"] = "secret"
    verify_master()
    namespace = get("namespace", NAMESPACE, False)
    require(namespace.get("metadata", {}).get("labels", {}).get("app.kubernetes.io/part-of") == PROJECT,
            "Expected an owned, already installed prod namespace")
    for kind, name in SCOPED + CLUSTER:
        require(owned(get(kind, name, (kind, name) in SCOPED), scoped=(kind, name) in SCOPED),
                "Foreign ingress resource: " + kind + "/" + name)
    require(owned(get("ingress", "task-api"), release="rahmati-task-api"), "Foreign application Ingress")
    ports_unclaimed(json.loads(kube("get", "pods", "--all-namespaces", "-o", "json")))
    values = json.loads(run([HELM, "get", "values", "rahmati-task-api", "-n", NAMESPACE, "--all", "-o", "json"]))
    require(app_values_valid(values), "Existing prod release values differ from the pinned application")
    ingress = values.get("ingress", {})
    if ingress.get("enabled"):
        require(ingress.get("className") == "rahmati-traefik" and ingress.get("tlsSecret") == TLS_NAME and
                not ingress.get("host"), "Existing public ingress configuration differs")
    history = json.loads(run([HELM, "list", "-n", NAMESPACE, "--filter", "^rahmati-ingress$", "-o", "json"]))
    require(len(history) <= 1, "Unexpected ingress release count")
    if history:
        require(history[0].get("status") == "deployed" and history[0].get("chart", "").startswith("rahmati-ingress-"),
                "Ingress release is not deployed; inspect history/Pods before recovery")
    else:
        require(mode == "install", "Ingress release missing")
    if mode == "check":
        require(ingress.get("enabled") is True, "Application Ingress is not enabled")
    run([HELM, "lint", ROOT / "chart", "--namespace", NAMESPACE, "--strict"])
    actions = ACTIONS
    key, cert, created = ensure_certificate(mode)
    if created:
        actions.append("certificate_created")
    secret = get("secret", TLS_NAME)
    if secret:
        require(tls_secret_valid(secret, key, cert), "TLS Secret ownership or certificate/key data differs")
    else:
        require(mode == "install", "TLS Secret missing")
        body = {"apiVersion": "v1", "kind": "Secret", "type": "kubernetes.io/tls", "immutable": True,
            "metadata": {"name": TLS_NAME, "namespace": NAMESPACE, "labels": {
                "app.kubernetes.io/part-of": PROJECT, "app.kubernetes.io/managed-by": "Ansible"}},
            "data": {"tls.crt": base64.b64encode(cert.read_bytes()).decode(),
                     "tls.key": base64.b64encode(key.read_bytes()).decode()}}
        actions.append("tls_secret_creation_submitted")
        kube("create", "-f", "-", body=json.dumps(body), sensitive=True)
        actions.append("tls_secret_created")
    if not history:
        actions.append("ingress_install_submitted")
        run([HELM, "install", RELEASE, ROOT / "chart", "-n", NAMESPACE, "--wait=watcher", "--timeout", "180s"])
        actions.append("ingress_installed")
    if not ingress.get("enabled"):
        actions.append("application_ingress_upgrade_submitted")
        run([HELM, "upgrade", "rahmati-task-api", APP_ROOT / "chart", "-n", NAMESPACE, "--reuse-values",
             "--values", ROOT / "task-api-public-values.yaml", "--wait=watcher", "--timeout", "180s"])
        actions.append("application_ingress_enabled")
    kube("rollout", "status", "deployment/rahmati-ingress", "-n", NAMESPACE, "--timeout=180s")
    deployment = get("deployment", RELEASE)
    pod_spec = deployment.get("spec", {}).get("template", {}).get("spec", {})
    require(deployment.get("status", {}).get("readyReplicas") == 1 and
            deployment.get("spec", {}).get("replicas") == 1 and pod_spec.get("containers", [{}])[0].get("image") == IMAGE and
            pod_spec.get("nodeSelector", {}).get("kubernetes.io/hostname") == WORKER,
            "Actual ingress Deployment image/readiness/placement differs")
    actual_ingress = get("ingress", "task-api")
    require(actual_ingress.get("spec", {}).get("ingressClassName") == "rahmati-traefik" and
            actual_ingress.get("spec", {}).get("tls", [{}])[0].get("secretName") == TLS_NAME,
            "Actual application Ingress configuration differs")
    app_checks = json.loads(run(["python3", APP_ROOT / "verify_release.py", NAMESPACE, "prod", APP_IMAGE]))
    result = {"actions": actions, "namespace": NAMESPACE, "public_url": "https://" + PUBLIC_IP,
        "certificate_sha256": hashlib.sha256(ssl.PEM_cert_to_DER_cert(cert.read_text())).hexdigest(),
        "internal_application_checks": app_checks,
        "ingress_history": json.loads(run([HELM, "history", RELEASE, "-n", NAMESPACE, "-o", "json"])),
        "application_history": json.loads(run([HELM, "history", "rahmati-task-api", "-n", NAMESPACE, "-o", "json"]))}
    return result


if __name__ == "__main__":
    try:
        require(len(sys.argv) == 2, "Usage: https_cluster.py install|check")
        print(json.dumps(manage(sys.argv[1]), sort_keys=True))
    except (ValueError, KeyError, OSError, RuntimeError, subprocess.SubprocessError) as exc:
        print(json.dumps({"actions": ACTIONS, "failed": True}))
        raise SystemExit("HTTPS stage stopped: " + str(exc))

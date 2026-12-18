#!/usr/bin/env python3
"""Owned monitoring installation and API verification; no credential output."""
import base64
import http.client
import importlib.util
import json
import os
from pathlib import Path
import re
import secrets
import sys
import time
import urllib.parse
import urllib.error
import urllib.request

ROOT = Path("/opt/rahmati-devops/monitoring/0.12.0")
NAMESPACE = "rahmati-app-prod"
RELEASE = "rahmati-observability"
PROJECT = "rahmati-devops-final-project"
HELM = "/opt/rahmati-devops/helm/v4.3.3/helm"
RESOURCES = [("deployment", "prometheus"), ("deployment", "grafana"), ("service", "prometheus"),
             ("service", "grafana"), ("configmap", "rahmati-monitoring-config"), ("ingress", "grafana")]
ACTIONS = []
READ_RETRIES = 0


class APIReadError(RuntimeError):
    def __init__(self, message, retryable):
        super().__init__(message)
        self.retryable = retryable


def require(value, message):
    if not value:
        raise ValueError(message)


def api_module():
    path = Path("/opt/rahmati-devops/https/0.11.0/https_cluster.py")
    spec = importlib.util.spec_from_file_location("owned_https", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def secret_valid(value):
    meta = value.get("metadata", {})
    if (meta.get("name") != "grafana-admin" or meta.get("namespace") != NAMESPACE or
            meta.get("labels", {}).get("app.kubernetes.io/part-of") != PROJECT or
            meta.get("labels", {}).get("app.kubernetes.io/managed-by") != "Ansible" or
            value.get("immutable") is not True or value.get("type") != "Opaque"):
        return False
    try:
        password = base64.b64decode(value["data"]["admin-password"], validate=True).decode("ascii")
    except (KeyError, ValueError, UnicodeError):
        return False
    return re.fullmatch(r"[A-Za-z0-9_-]{40,128}", password) is not None


def request(base, path, password=None):
    global READ_RETRIES
    headers = {}
    if password is not None:
        headers["Authorization"] = "Basic " + base64.b64encode(("admin:" + password).encode()).decode()
    req = urllib.request.Request(base + path, headers=headers)
    endpoint = base + path.split("?", 1)[0]
    reason = "read failed"
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=20) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            status = error.code
            error.close()
            reason = "HTTP " + str(status)
            if status not in (429, 500, 502, 503, 504):
                raise APIReadError("GET " + endpoint + ": " + reason, False) from None
        except (OSError, http.client.HTTPException) as error:
            reason = type(error).__name__
        except ValueError:
            raise APIReadError("GET " + endpoint + ": invalid JSON response", False) from None
        if attempt < 2:
            READ_RETRIES += 1
            time.sleep(2)
    raise APIReadError("GET " + endpoint + ": " + reason + " after 3 read attempts", True)


def service_base(api, name, port):
    return "http://" + api.get("service", name)["spec"]["clusterIP"] + ":" + str(port)


def prom_query(base, expression):
    result = request(base, "/api/v1/query?" + urllib.parse.urlencode({"query": expression}))
    require(result.get("status") == "success", "Prometheus query failed")
    return result["data"]["result"]


def verify(api):
    prom = service_base(api, "prometheus", 9090)
    targets = request(prom, "/api/v1/targets")["data"]["activeTargets"]
    app_targets = [t for t in targets if t.get("labels", {}).get("job") == "task-api"]
    require(len(app_targets) == 2 and {t["labels"].get("environment") for t in app_targets} == {"dev", "prod"} and
            all(t.get("health") == "up" for t in app_targets), "Both application targets must be up")
    rules = request(prom, "/api/v1/rules")["data"]["groups"]
    alerts = [r for group in rules for r in group.get("rules", []) if r.get("type") == "alerting"]
    require({r.get("name") for r in alerts} == {"TaskApiDown", "TaskBacklogHigh"} and
            all(r.get("health") == "ok" for r in alerts), "Expected two healthy Prometheus alert rules")
    require(len(prom_query(prom, 'rahmati_tasks{job="task-api",state="pending"}')) == 2, "Application task metrics missing")
    secret = api.get("secret", "grafana-admin")
    require(secret_valid(secret), "Grafana credential ownership/data differs")
    password = base64.b64decode(secret["data"]["admin-password"]).decode()
    grafana = service_base(api, "grafana", 3000)
    require(request(grafana, "/grafana/api/health").get("database") == "ok", "Grafana database is not ready")
    dashboard = request(grafana, "/grafana/api/dashboards/uid/rahmati-task-api", password)
    require(dashboard.get("dashboard", {}).get("uid") == "rahmati-task-api" and
            len(dashboard["dashboard"].get("panels", [])) >= 5, "Provisioned dashboard missing")
    datasource = request(grafana, "/grafana/api/datasources/uid/rahmati-prometheus/health", password)
    require(datasource.get("status") == "OK", "Grafana cannot query Prometheus")
    return {"application_targets": {t["labels"]["environment"]: t["health"] for t in app_targets},
            "rules_loaded": sorted(r["name"] for r in alerts), "grafana_database": "ok",
            "dashboard_uid": "rahmati-task-api", "datasource": "healthy",
            "grafana_url": "https://95.38.177.1/grafana/"}


def verify_ready(api, timeout=120):
    deadline = time.monotonic() + timeout
    for attempt in range(30):
        try:
            return verify(api)
        except (ValueError, KeyError, OSError, APIReadError) as error:
            if isinstance(error, APIReadError) and not error.retryable:
                raise
            if attempt == 29 or time.monotonic() >= deadline:
                raise
            time.sleep(3)


def manage(mode, available_mib):
    require(mode in ("install", "check"), "Mode must be install or check")
    os.environ["KUBECONFIG"] = "/etc/kubernetes/admin.conf"
    os.environ["HELM_DRIVER"] = "secret"
    api = api_module()
    api.verify_master()
    namespace = api.get("namespace", NAMESPACE, False)
    require(namespace.get("metadata", {}).get("labels", {}).get("app.kubernetes.io/part-of") == PROJECT, "Prod namespace ownership differs")
    for kind, name in RESOURCES:
        require(api.owned(api.get(kind, name), release=RELEASE), "Foreign monitoring resource: " + kind + "/" + name)
    releases = json.loads(api.run([HELM, "list", "-n", NAMESPACE, "--filter", "^rahmati-observability$", "-o", "json"]))
    require(len(releases) <= 1, "Unexpected monitoring release count")
    if releases:
        require(releases[0].get("status") == "deployed" and releases[0].get("chart", "").startswith("rahmati-observability-"),
                "Monitoring release is not deployed; inspect it before recovery")
    else:
        require(mode == "install" and available_mib >= 900, "Initial install needs at least 900 MiB available on Worker")
    secret = api.get("secret", "grafana-admin")
    if secret:
        require(secret_valid(secret), "Foreign or malformed Grafana credential")
    else:
        require(mode == "install" and not releases, "Existing monitoring credential is missing")
    api.run([HELM, "lint", ROOT / "chart", "--namespace", NAMESPACE, "--strict"])
    if not secret:
        secret = {"apiVersion": "v1", "kind": "Secret", "type": "Opaque", "immutable": True,
            "metadata": {"name": "grafana-admin", "namespace": NAMESPACE, "labels": {
                "app.kubernetes.io/part-of": PROJECT, "app.kubernetes.io/managed-by": "Ansible"}},
            "data": {"admin-password": base64.b64encode(secrets.token_urlsafe(36).encode()).decode()}}
        ACTIONS.append("grafana_secret_creation_submitted")
        api.kube("create", "-f", "-", body=json.dumps(secret), sensitive=True)
    role = api.get("role", "rahmati-ingress")
    require(api.owned(role, release="rahmati-ingress"), "Ingress role ownership differs")
    status_rule = [r for r in role.get("rules", []) if r.get("resources") == ["ingresses/status"]]
    require(len(status_rule) == 1, "Unexpected ingress status RBAC")
    if "grafana" not in status_rule[0].get("resourceNames", []):
        require(mode == "install", "Ingress status permission for Grafana is not installed")
        ACTIONS.append("ingress_role_upgrade_submitted")
        api.run([HELM, "upgrade", "rahmati-ingress", ROOT / "ingress-chart", "-n", NAMESPACE,
                 "--reuse-values", "--wait=watcher", "--timeout", "180s"])
    if not releases:
        ACTIONS.append("monitoring_install_submitted")
        api.run([HELM, "install", RELEASE, ROOT / "chart", "-n", NAMESPACE, "--wait=watcher", "--timeout", "300s"])
    lock = json.loads((ROOT / "image-lock.json").read_text())
    for row in lock["images"]:
        deployment = api.get("deployment", row["name"])
        spec = deployment.get("spec", {}).get("template", {}).get("spec", {})
        require(deployment.get("status", {}).get("readyReplicas") == 1 and
                spec.get("nodeSelector", {}).get("kubernetes.io/hostname") == "rahmatik8sworker01" and
                spec.get("containers", [{}])[0].get("image") == row["repository"] + "@" + row["digest"],
                "Actual monitoring image/readiness/Worker differs")
    checks = verify_ready(api)
    return {"actions": ACTIONS, "checks": checks, "api_read_retries": READ_RETRIES,
            "history": json.loads(api.run([HELM, "history", RELEASE, "-n", NAMESPACE, "-o", "json"]))}


if __name__ == "__main__":
    try:
        require(len(sys.argv) == 3, "Usage: monitor_cluster.py install|check WORKER_AVAILABLE_MIB")
        print(json.dumps(manage(sys.argv[1], int(sys.argv[2])), sort_keys=True))
    except Exception as exc:
        print(json.dumps({"actions": ACTIONS, "failed": True}))
        raise SystemExit("Monitoring stopped: " + str(exc))

#!/usr/bin/env python3
"""Run on the control plane; record assertions, never the write credential."""
import json
import subprocess
import sys
import urllib.request


# This program executes inside the existing application container. Its token is
# read from its own environment, never passed to kubectl or returned as output.
POD_CHECK = r'''
import json, os, urllib.error, urllib.request, uuid
base = "http://task-api." + os.environ["POD_TEST_NAMESPACE"] + ".svc.cluster.local:8080"
token = os.environ["APP_API_TOKEN"]
def request(path, method="GET", data=None, authenticated=False, expected=200):
    headers = {"Content-Type": "application/json"}
    if authenticated: headers["X-API-Key"] = token
    body = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(base + path, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as response:
            status, content = response.status, response.read()
    except urllib.error.HTTPError as error:
        status, content = error.code, error.read()
    if status != expected: raise RuntimeError("Unexpected HTTP status for " + method + " " + path.split("/")[1])
    return content
assert json.loads(request("/health"))["status"] == "ok"
assert json.loads(request("/readyz"))["status"] == "ready"
request("/tasks", "POST", {"title": "unauthorized probe"}, expected=401)
created = json.loads(request("/tasks", "POST", {"title": "helm-probe-" + uuid.uuid4().hex}, True, 201))
path = "/tasks/" + created["id"]
try:
    assert json.loads(request(path))["id"] == created["id"]
    assert json.loads(request(path, "PATCH", {"completed": True}, True))["completed"] is True
    assert b"rahmati_http_requests_total" in request("/metrics")
    assert b"rahmati_tasks" in request("/metrics")
finally:
    request(path, "DELETE", authenticated=True, expected=204)
request(path, expected=404)
print(json.dumps({"service_dns": "passed", "service_http_from_pod": "passed", "unauthorized_write": "rejected", "authenticated_crud": "passed", "metrics": "passed", "probe_task_cleanup": "passed"}))
'''


def require(condition, message):
    if not condition:
        raise ValueError(message)


def kubectl(namespace, *arguments):
    return subprocess.check_output(["kubectl", "--namespace", namespace, *arguments], text=True, timeout=90)


def read_json(namespace, kind, name):
    return json.loads(kubectl(namespace, "get", kind, name, "-o", "json"))


def verify(namespace, environment, image):
    require(environment in ("dev", "prod") and namespace == "rahmati-app-" + environment, "Unexpected application namespace")
    deployment = read_json(namespace, "deployment", "task-api")
    require(deployment["spec"]["replicas"] == 1, "Expected exactly one memory-backed replica")
    require(deployment.get("status", {}).get("readyReplicas") == 1, "Deployment is not ready")
    require(deployment["spec"]["strategy"]["type"] == "Recreate", "Unexpected update strategy")
    spec = deployment["spec"]["template"]["spec"]
    require(spec.get("automountServiceAccountToken") is False, "Unexpected service account mount")
    require(spec.get("securityContext", {}).get("runAsNonRoot") is True, "Nonroot policy missing")
    api = spec["containers"][0]
    require(api["image"] == image, "Deployment image differs from the published digest")
    for key in ("startupProbe", "readinessProbe", "livenessProbe"):
        require("httpGet" in api.get(key, {}), "HTTP probe missing: " + key)
    service = read_json(namespace, "service", "task-api")
    require(service["spec"]["type"] == "ClusterIP", "Expected an internal ClusterIP Service")
    config = read_json(namespace, "configmap", "task-api-config")["data"]
    require(config["APP_ENV"] == environment, "Wrong environment ConfigMap")
    base = "http://" + service["spec"]["clusterIP"] + ":8080"
    with urllib.request.urlopen(base + "/health", timeout=5) as response:
        health = json.load(response)
    require(health == {"status": "ok", "version": "0.8.0"}, "Service health/version differs")
    with urllib.request.urlopen(base + "/info", timeout=5) as response:
        info = json.load(response)
    require(info["environment"] == environment and info["message"] == config["APP_MESSAGE"], "Running configuration differs")
    require(info["writes_enabled"] is True and info["storage"] == "memory", "Application credentials/storage differ")
    require(info["max_tasks"] == int(config["APP_MAX_TASKS"]), "Application task limit differs")
    pods = json.loads(kubectl(namespace, "get", "pods", "-l", "app.kubernetes.io/instance=rahmati-task-api", "-o", "json"))["items"]
    pods = [p for p in pods if not p.get("metadata", {}).get("deletionTimestamp")]
    require(len(pods) == 1, "Expected one active application Pod")
    pod = pods[0]
    require(pod["spec"]["nodeName"] == "rahmatik8sworker01", "Application is not on the intended Worker")
    require(pod["spec"]["containers"][0]["image"] == image, "Pod image differs from Deployment")
    checks = json.loads(kubectl(namespace, "exec", pod["metadata"]["name"], "--", "env", "POD_TEST_NAMESPACE=" + namespace, "python", "-c", POD_CHECK))
    return {"namespace": namespace, "environment": environment, "version": health["version"],
            "image": image, "message": info["message"], "worker": pod["spec"]["nodeName"],
            "service_cluster_ip": service["spec"]["clusterIP"], "control_plane_to_service": "passed",
            "http_probes": "configured and Deployment ready", **checks}


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit("Usage: verify_release.py NAMESPACE ENVIRONMENT IMAGE")
    try:
        print(json.dumps(verify(*sys.argv[1:]), sort_keys=True))
    except (ValueError, KeyError, OSError, subprocess.SubprocessError) as exc:
        raise SystemExit("Application verification failed: " + str(exc))

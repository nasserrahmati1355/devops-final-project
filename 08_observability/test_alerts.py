#!/usr/bin/env python3
"""Deliberately trigger and resolve two alerts on an empty lab dev application."""
__test__ = False  # This is an explicit lab operation, never an auto-collected pytest test.
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import signal
import sys
import time

spec = importlib.util.spec_from_file_location("monitor", Path(__file__).with_name("monitor_cluster.py"))
monitor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(monitor)
DEV = "rahmati-app-dev"
EVENTS = []
RECEIPT_PATH = None
PHASE = "initial_checks"
CLEANUP = {"probe_tasks_removed": False, "dev_replica_restored": False}

POD_CODE = r'''
import json, os, sys, urllib.request, urllib.error, uuid
def req(path, method="GET", body=None):
    request=urllib.request.Request("http://127.0.0.1:8080"+path,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type":"application/json","X-API-Key":os.environ["APP_API_TOKEN"]},method=method)
    try:
        with urllib.request.urlopen(request,timeout=5) as r:
            raw=r.read();return json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        if method=="DELETE" and e.code==404:return None
        raise
mode=sys.argv[1]
if mode=="status": print(json.dumps({"count":req("/tasks")["count"]}))
elif mode=="create":
    assert req("/tasks")["count"]==0,"Dev data is not empty"
    created=[]
    try:
        for i in range(11):
            created.append(req("/tasks","POST",{"title":"alert-probe-"+uuid.uuid4().hex})["id"])
    except BaseException:
        for task_id in created:req("/tasks/"+task_id,"DELETE")
        raise
    print(json.dumps({"ids":created}))
elif mode=="delete":
    for task_id in json.loads(sys.argv[2]):req("/tasks/"+str(uuid.UUID(task_id)),"DELETE")
    print(json.dumps({"cleanup":"passed"}))
else:raise ValueError("Unknown probe action")
'''


def save_receipt(status):
    if RECEIPT_PATH is None:
        return
    value = {"status": status, "phase": PHASE, "events": EVENTS, "cleanup": CLEANUP,
             "timestamp_utc": datetime.now(timezone.utc).isoformat()}
    temporary = RECEIPT_PATH.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, sort_keys=True))
    temporary.chmod(0o600)
    os.replace(temporary, RECEIPT_PATH)


def event(alert, state):
    EVENTS.append({"alert": alert, "state": state, "environment": "dev",
                   "timestamp_utc": datetime.now(timezone.utc).isoformat()})
    save_receipt("running")


def wait_alert(prom, name, firing, timeout=150):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        rows = monitor.request(prom, "/api/v1/alerts")["data"]["alerts"]
        found = any(r.get("labels", {}).get("alertname") == name and
                    r["labels"].get("environment") == "dev" and r.get("state") == "firing" for r in rows)
        if found == firing:
            event(name, "firing" if firing else "resolved")
            return
        time.sleep(5)
    raise ValueError("Timed out waiting for " + name + (" firing" if firing else " resolution"))


def dev_probe(api, mode, ids=None):
    pods = json.loads(api.kube("get", "pods", "-n", DEV, "-l", "app.kubernetes.io/instance=rahmati-task-api", "-o", "json"))["items"]
    pods = [p for p in pods if not p.get("metadata", {}).get("deletionTimestamp")]
    monitor.require(len(pods) == 1, "Expected one dev Pod")
    args = ["exec", "-n", DEV, pods[0]["metadata"]["name"], "--", "python", "-c", POD_CODE, mode]
    if ids is not None:
        args.append(json.dumps(ids))
    return json.loads(api.kube(*args))


def test():
    global PHASE
    EVENTS.clear()
    CLEANUP.update(probe_tasks_removed=False, dev_replica_restored=False)
    PHASE = "initial_checks"
    save_receipt("running")
    api = monitor.api_module()
    api.verify_master()
    monitor.verify(api)
    deployment = json.loads(api.kube("get", "deployment", "task-api", "-n", DEV, "-o", "json"))
    meta = deployment.get("metadata", {})
    monitor.require(meta.get("labels", {}).get("app.kubernetes.io/part-of") == monitor.PROJECT and
                    meta.get("annotations", {}).get("meta.helm.sh/release-name") == "rahmati-task-api" and
                    meta["annotations"].get("meta.helm.sh/release-namespace") == DEV and
                    deployment.get("spec", {}).get("replicas") == 1 and deployment.get("status", {}).get("readyReplicas") == 1,
                    "Dev deployment ownership or replica count differs")
    monitor.require(dev_probe(api, "status")["count"] == 0, "Dev contains tasks; empty it intentionally before this destructive lab test")
    prom = monitor.service_base(api, "prometheus", 9090)
    PHASE = "backlog_test"
    ids = dev_probe(api, "create")["ids"]
    try:
        wait_alert(prom, "TaskBacklogHigh", True)
    finally:
        dev_probe(api, "delete", ids)
        CLEANUP["probe_tasks_removed"] = True
        save_receipt("running")
    wait_alert(prom, "TaskBacklogHigh", False)
    monitor.require(dev_probe(api, "status")["count"] == 0, "Dev probe cleanup failed")
    PHASE = "down_test"
    try:
        api.kube("scale", "deployment/task-api", "-n", DEV, "--replicas=0")
        wait_alert(prom, "TaskApiDown", True)
    finally:
        api.kube("scale", "deployment/task-api", "-n", DEV, "--replicas=1")
        api.kube("rollout", "status", "deployment/task-api", "-n", DEV, "--timeout=180s")
        CLEANUP["dev_replica_restored"] = True
        save_receipt("running")
    wait_alert(prom, "TaskApiDown", False)
    PHASE = "final_checks"
    save_receipt("running")
    monitor.verify(api)
    PHASE = "completed"
    save_receipt("passed")
    return {"events": EVENTS, "dev_replica_restored": 1, "probe_tasks_removed": True,
            "prod_not_scaled": True, "status": "both alerts fired and resolved"}


if __name__ == "__main__":
    RECEIPT_PATH = monitor.ROOT / "alert-test-latest.json"
    def interrupted(signum, frame):
        raise RuntimeError("Alert test interrupted; running cleanup")
    for signum in [signal.SIGTERM, signal.SIGINT] + ([signal.SIGHUP] if hasattr(signal, "SIGHUP") else []):
        signal.signal(signum, interrupted)
    try:
        print(json.dumps(test(), sort_keys=True))
    except Exception as exc:
        print(json.dumps({"events": EVENTS, "failed": True, "phase": PHASE, "cleanup": CLEANUP}), flush=True)
        try:
            save_receipt("failed")
        except OSError:
            print("Could not save the remote alert receipt", file=sys.stderr)
        raise SystemExit("Alert test stopped: " + str(exc))

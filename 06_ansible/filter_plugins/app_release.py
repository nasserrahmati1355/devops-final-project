"""Strict guards for the dedicated application namespace and Helm resources."""
import base64
import json
import re

PROJECT = "rahmati-devops-final-project"


def app_json_object(text):
    value = json.loads(text) if text.strip() else {}
    if not isinstance(value, dict):
        raise ValueError("Expected a Kubernetes JSON object")
    return value


def app_owned_namespace(value):
    return not value or value.get("metadata", {}).get("labels", {}).get("app.kubernetes.io/part-of") == PROJECT


def app_owned_objects(value, namespace):
    rows = value.get("items", []) if value.get("kind") == "List" else ([value] if value else [])
    allowed = {("Deployment", "task-api"), ("Service", "task-api"),
               ("ConfigMap", "task-api-config"), ("Ingress", "task-api")}
    for row in rows:
        metadata = row.get("metadata", {})
        annotations = metadata.get("annotations", {})
        labels = metadata.get("labels", {})
        if ((row.get("kind"), metadata.get("name")) not in allowed or
                metadata.get("namespace") != namespace or
                labels.get("app.kubernetes.io/part-of") != PROJECT or
                labels.get("app.kubernetes.io/managed-by") != "Helm" or
                annotations.get("meta.helm.sh/release-name") != "rahmati-task-api" or
                annotations.get("meta.helm.sh/release-namespace") != namespace):
            return False
    return True


def app_valid_secret(value, namespace):
    metadata = value.get("metadata", {})
    if (metadata.get("name") != "task-api-credentials" or metadata.get("namespace") != namespace or
            metadata.get("labels", {}).get("app.kubernetes.io/part-of") != PROJECT or
            metadata.get("labels", {}).get("app.kubernetes.io/managed-by") != "Ansible" or
            value.get("type") != "Opaque"):
        return False
    try:
        token = base64.b64decode(value["data"]["APP_API_TOKEN"], validate=True).decode("ascii")
    except (KeyError, ValueError, UnicodeError):
        return False
    return re.fullmatch(r"[A-Za-z0-9_-]{24,128}", token) is not None


def app_cluster_ready(value):
    expected = {"rahmatik8smaster01": "10.20.30.100", "rahmatik8sworker01": "10.20.30.234"}
    rows = value.get("items", [])
    if len(rows) != 2 or {r.get("metadata", {}).get("name") for r in rows} != set(expected):
        return False
    for row in rows:
        status = row.get("status", {})
        if expected[row["metadata"]["name"]] not in {
                a.get("address") for a in status.get("addresses", []) if a.get("type") == "InternalIP"}:
            return False
        if not any(c.get("type") == "Ready" and c.get("status") == "True" for c in status.get("conditions", [])):
            return False
    return True


class FilterModule:
    def filters(self):
        return {name: value for name, value in globals().items() if name.startswith("app_") and callable(value)}

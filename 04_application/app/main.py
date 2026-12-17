"""HTTP task API with bounded memory, protected writes and Prometheus metrics."""
from datetime import datetime, timezone
import hmac
from threading import Lock
from time import perf_counter
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException, Request, Response, Security
from fastapi.security import APIKeyHeader
from prometheus_client import CollectorRegistry, Counter, Gauge, Histogram, generate_latest, CONTENT_TYPE_LATEST
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app import __version__
from app.config import Settings

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]


class NewTask(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Title


class TaskUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    completed: bool = Field(strict=True)


class Task(BaseModel):
    id: UUID
    title: str
    completed: bool
    created_at: datetime


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_environment()
    api = FastAPI(title="Rahmati Task API", version=__version__)
    registry = CollectorRegistry()
    requests = Counter("rahmati_http_requests_total", "Completed HTTP requests",
                       ["method", "route", "status"], registry=registry)
    latency = Histogram("rahmati_http_request_duration_seconds", "HTTP response duration",
                        ["method", "route"], buckets=(.01, .05, .1, .25, .5, 1, 2, 5), registry=registry)
    task_gauge = Gauge("rahmati_tasks", "Tasks in this process by state", ["state"], registry=registry)
    tasks: dict[UUID, Task] = {}
    lock = Lock()

    def update_task_metrics():
        # Call only while holding the task lock, preserving consistent counts.
        pending = sum(not task.completed for task in tasks.values())
        task_gauge.labels(state="pending").set(pending)
        task_gauge.labels(state="completed").set(len(tasks) - pending)
        task_gauge.labels(state="total").set(len(tasks))

    update_task_metrics()
    api_key = APIKeyHeader(name="X-API-Key", auto_error=False)

    def require_key(key: str | None = Security(api_key)):
        if not settings.api_token:
            raise HTTPException(status_code=503, detail="Write access is not configured")
        if key is None or not hmac.compare_digest(key.encode(), settings.api_token.encode()):
            raise HTTPException(status_code=401, detail="Invalid API key")

    @api.middleware("http")
    async def observe(request: Request, call_next):
        started = perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            # Use route templates, never raw task IDs or arbitrary request paths.
            if request.url.path != "/metrics":
                matched = request.scope.get("route")
                route = getattr(matched, "path", "__unmatched__")
                method = request.method if request.method in {"GET", "POST", "PATCH", "DELETE", "HEAD", "OPTIONS"} else "OTHER"
                requests.labels(method=method, route=route, status=str(status)).inc()
                latency.labels(method=method, route=route).observe(perf_counter() - started)

    @api.get("/health")
    def health():
        return {"status": "ok", "version": __version__}

    @api.get("/readyz")
    def ready():
        return {"status": "ready"}

    @api.get("/info")
    def info():
        return {"name": "rahmati-task-api", "version": __version__,
                "environment": settings.environment, "message": settings.message,
                "storage": "memory", "max_tasks": settings.max_tasks,
                "writes_enabled": bool(settings.api_token)}

    @api.get("/tasks")
    def list_tasks():
        with lock:
            return {"items": [task.model_copy() for task in tasks.values()], "count": len(tasks)}

    @api.post("/tasks", status_code=201, response_model=Task, dependencies=[Security(require_key)])
    def create_task(body: NewTask):
        with lock:
            if len(tasks) >= settings.max_tasks:
                raise HTTPException(status_code=409, detail="Task capacity reached")
            task = Task(id=uuid4(), title=body.title, completed=False, created_at=datetime.now(timezone.utc))
            tasks[task.id] = task
            update_task_metrics()
            return task.model_copy()

    @api.get("/tasks/{task_id}", response_model=Task)
    def get_task(task_id: UUID):
        with lock:
            if task_id not in tasks:
                raise HTTPException(status_code=404, detail="Task not found")
            return tasks[task_id].model_copy()

    @api.patch("/tasks/{task_id}", response_model=Task, dependencies=[Security(require_key)])
    def update_task(task_id: UUID, body: TaskUpdate):
        with lock:
            if task_id not in tasks:
                raise HTTPException(status_code=404, detail="Task not found")
            tasks[task_id] = tasks[task_id].model_copy(update={"completed": body.completed})
            update_task_metrics()
            return tasks[task_id].model_copy()

    @api.delete("/tasks/{task_id}", status_code=204, dependencies=[Security(require_key)])
    def delete_task(task_id: UUID):
        with lock:
            if task_id not in tasks:
                raise HTTPException(status_code=404, detail="Task not found")
            del tasks[task_id]
            update_task_metrics()
        return Response(status_code=204)

    @api.get("/metrics", include_in_schema=False)
    def metrics():
        return Response(content=generate_latest(registry), headers={"Content-Type": CONTENT_TYPE_LATEST})

    return api


app = create_app()

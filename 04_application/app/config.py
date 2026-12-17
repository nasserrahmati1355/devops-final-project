"""Explicit environment configuration; never include secret values in errors."""
from dataclasses import dataclass, field
import os
import re


@dataclass(frozen=True)
class Settings:
    environment: str = "dev"
    message: str = "DevOps final project"
    api_token: str = field(default="", repr=False)
    max_tasks: int = 200

    def __post_init__(self):
        if self.environment not in ("dev", "test", "prod"):
            raise ValueError("APP_ENV must be dev, test or prod")
        if not 1 <= len(self.message) <= 160:
            raise ValueError("APP_MESSAGE must contain 1 through 160 characters")
        if self.api_token and not re.fullmatch(r"[A-Za-z0-9_-]{24,128}", self.api_token):
            raise ValueError("APP_API_TOKEN must contain 24 through 128 URL-safe characters")
        if self.environment == "prod" and not self.api_token:
            raise ValueError("APP_API_TOKEN is required in prod")
        if type(self.max_tasks) is not int or not 1 <= self.max_tasks <= 10000:
            raise ValueError("APP_MAX_TASKS must be an integer from 1 through 10000")

    @classmethod
    def from_environment(cls):
        try:
            max_tasks = int(os.environ.get("APP_MAX_TASKS", "200"))
        except ValueError:
            raise ValueError("APP_MAX_TASKS must be an integer") from None
        return cls(environment=os.environ.get("APP_ENV", "dev"),
                   message=os.environ.get("APP_MESSAGE", "DevOps final project"),
                   api_token=os.environ.get("APP_API_TOKEN", ""), max_tasks=max_tasks)

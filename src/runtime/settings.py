import os
from pathlib import Path


def _load_dotenv(path: Path) -> None:
    if not path.is_file():
        return
    with path.open() as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            value = value.strip()
            if key and key not in os.environ:
                os.environ[key] = value


class Settings:
    def __init__(
        self,
        app_host: str,
        app_port: int,
        github_token: str,
        github_webhook_secret: str,
    ) -> None:
        self.app_host = app_host
        self.app_port = app_port
        self.github_token = github_token
        self.github_webhook_secret = github_webhook_secret

    @classmethod
    def from_env(cls) -> "Settings":
        _load_dotenv(Path(__file__).parents[2] / ".env")
        errors: list[str] = []

        app_host = os.environ.get("APP_HOST", "").strip()
        if not app_host:
            errors.append("APP_HOST is required")

        app_port_raw = os.environ.get("APP_PORT", "").strip()
        app_port: int | None = None
        if not app_port_raw:
            errors.append("APP_PORT is required")
        else:
            try:
                app_port = int(app_port_raw)
            except ValueError:
                errors.append(f"APP_PORT must be an integer, got: {app_port_raw!r}")

        github_token = os.environ.get("GITHUB_TOKEN", "").strip()
        if not github_token:
            errors.append("GITHUB_TOKEN is required")

        github_webhook_secret = os.environ.get("GITHUB_WEBHOOK_SECRET", "").strip()
        if not github_webhook_secret:
            errors.append("GITHUB_WEBHOOK_SECRET is required")

        if errors:
            raise ValueError("Settings validation failed:\n" + "\n".join(f"  - {e}" for e in errors))

        return cls(
            app_host=app_host,
            app_port=app_port,
            github_token=github_token,
            github_webhook_secret=github_webhook_secret,
        )

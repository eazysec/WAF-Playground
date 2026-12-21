from pathlib import Path

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "sqlite:///./waf_playground.db"
    backend_host: str = "127.0.0.1"
    backend_port: int = 8000
    app_version: str = "0.2.0"
    env: str = "production"  # development | production
    max_body_bytes: int = 1 * 1024 * 1024
    allowed_origins: list[str] = ["http://127.0.0.1:8000", "http://127.0.0.1:5173"]
    runner_api_token: str = ""
    heartbeat_expiry_seconds: int = 90
    learning_root: Path | None = None

    @property
    def database_path(self) -> str:
        """Chemin fichier dérivé de database_url — API et CLI utilisent toujours le même fichier."""
        url = self.database_url
        if url.startswith("sqlite:///"):
            return url[len("sqlite:///"):]
        return url

    class Config:
        env_prefix = "WAF_"


settings = Settings()

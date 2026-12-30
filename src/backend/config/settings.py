from pathlib import Path

from pydantic import PositiveFloat, PositiveInt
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
    observability_collector_root: Path | None = None
    observability_poll_seconds: PositiveFloat = 2
    observability_reconcile_seconds: PositiveInt = 60
    persist_target_observations: bool = False
    observability_quota_bytes: PositiveInt | None = None
    observability_warning_percent: int = 0
    observability_critical_percent: int = 0
    learning_root: Path | None = None
    waf_config_volume_path: Path | None = None
    # Chemin du journal d'audit WAF natif partagé (WAF_AUDIT_LOG_PATH).
    # Si défini, le collecteur lit ce fichier en mode shared_source pour tous les runs terminaux.
    # Format attendu : JSON ModSecurity (SecAuditLogFormat JSON, une transaction par ligne).
    audit_log_path: Path | None = None
    # Chemin du volume d'acquittement WAF (WAF_ACK_VOLUME_PATH).
    # Le watcher écrit config-ack.json dans ce volume ; le backend le lit pour vérifier l'application.
    waf_ack_volume_path: Path | None = None
    # Durée de réconciliation pour les shots Playground (WAF_PLAYGROUND_RECONCILE_SECONDS).
    # Plus longue que observability_reconcile_seconds pour capturer les événements WAF tardifs.
    playground_reconcile_seconds: int = 300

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

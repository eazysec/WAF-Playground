from typing import Protocol, Optional, runtime_checkable
from core.domain.entities import Campaign, Adapter, WafInstance, ConfigurationSnapshot


@runtime_checkable
class CampaignRepositoryPort(Protocol):
    def create(self, name: str, description: Optional[str] = None) -> Campaign: ...
    def get(self, id: str) -> Campaign: ...
    def list(self, limit: int = 20, offset: int = 0) -> tuple[list[Campaign], int]: ...
    def update_status(self, id: str, status: str) -> Campaign: ...


@runtime_checkable
class AdapterRepositoryPort(Protocol):
    def create(
        self,
        name: str,
        adapter_type: str,
        contract_version: str,
        version: Optional[str] = None,
    ) -> Adapter: ...
    def get(self, id: str) -> Adapter: ...
    def list(self) -> list[Adapter]: ...


@runtime_checkable
class WafInstanceRepositoryPort(Protocol):
    def create(self, adapter_id: str, name: str) -> WafInstance: ...
    def get(self, id: str) -> WafInstance: ...


@runtime_checkable
class ConfigurationSnapshotRepositoryPort(Protocol):
    def create(
        self,
        waf_instance_id: str,
        snapshot_hash: str,
        config_data: str,
        **kwargs,
    ) -> ConfigurationSnapshot: ...
    def get(self, id: str) -> ConfigurationSnapshot: ...

"""Service campagne — orchestration métier."""
from typing import Optional
from core.domain.entities import Campaign
from core.ports.repositories import CampaignRepositoryPort


class CampaignService:
    def __init__(self, repo: CampaignRepositoryPort):
        self.repo = repo

    def create_campaign(self, name: str, description: Optional[str] = None) -> Campaign:
        return self.repo.create(name=name, description=description)

    def get_campaign(self, id: str) -> Campaign:
        return self.repo.get(id)

    def list_campaigns(
        self, limit: int = 20, offset: int = 0
    ) -> tuple[list[Campaign], int]:
        return self.repo.list(limit=limit, offset=offset)

    def start_campaign(self, id: str) -> Campaign:
        return self.repo.update_status(id, "running")

    def complete_campaign(self, id: str) -> Campaign:
        return self.repo.update_status(id, "completed")

    def archive_campaign(self, id: str) -> Campaign:
        return self.repo.update_status(id, "archived")

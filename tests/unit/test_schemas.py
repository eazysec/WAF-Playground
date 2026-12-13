import pytest
from pydantic import ValidationError
from backend.api.schemas.campaigns import CampaignCreate, CampaignResponse
from backend.api.schemas.adapters import AdapterCreate


def test_campaign_create_valid_camelcase():
    """Payload camelCase valide → accepté."""
    data = {"name": "Test Campaign"}
    obj = CampaignCreate.model_validate(data)
    assert obj.name == "Test Campaign"


def test_campaign_create_rejects_snake_case():
    """snake_case dans le corps → 422 (extra forbid)."""
    with pytest.raises(ValidationError):
        CampaignCreate.model_validate({"name": "x", "unknown_field": "y"})


def test_campaign_create_rejects_extra_fields():
    with pytest.raises(ValidationError):
        CampaignCreate.model_validate({"name": "x", "malicious": "injection"})


def test_adapter_type_validation():
    with pytest.raises(ValidationError):
        AdapterCreate.model_validate(
            {
                "name": "x",
                "adapterType": "unknown-waf",
                "contractVersion": "1.0",
            }
        )


def test_adapter_type_valid():
    obj = AdapterCreate.model_validate(
        {"name": "x", "adapterType": "modsecurity-crs", "contractVersion": "1.0"}
    )
    assert obj.adapter_type == "modsecurity-crs"


def test_campaign_name_too_short():
    with pytest.raises(ValidationError):
        CampaignCreate.model_validate({"name": ""})


def test_campaign_response_camelcase_serialization():
    """CampaignResponse sérialise en camelCase."""
    obj = CampaignResponse(
        id="abc",
        name="Test",
        description=None,
        status="draft",
        created_at="2026-12-12T00:00:00Z",
        updated_at="2026-12-12T00:00:00Z",
    )
    data = obj.model_dump(by_alias=True)
    assert "createdAt" in data
    assert "updatedAt" in data
    assert "created_at" not in data

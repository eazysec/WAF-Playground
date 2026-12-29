"""
tests/lot12/test_target_catalogue.py — Tests TDD LOT-12 : TargetCatalogue.

Périmètre :
- Chargement catalogue valide depuis un fichier YAML
- Rejet d'un id invalide ([a-z0-9-]+ non respecté)
- Rejet d'un waf_vhost avec métacaractère
- Rejet d'une URL sans schéma HTTP
- get() sur target inconnue retourne None
- list_enabled() ne retourne que les targets enabled: true
- Catalogue absent → dict vide (pas d'erreur)
"""
from __future__ import annotations

import pytest
from pathlib import Path

from backend.infrastructure.target_catalogue import TargetCatalogue, TargetEntry


# ── Helpers ───────────────────────────────────────────────────────────────────

def _write_yml(tmp_path: Path, content: str) -> Path:
    p = tmp_path / "targets.yml"
    p.write_text(content, encoding="utf-8")
    return p


_VALID_YAML = """
targets:
  - id: default
    name: "Playground Target"
    waf_vhost: "target"
    waf_backend_url: "https://target:8001"
    baseline_url: "http://target-baseline:8001"
    tls_backend: true
    image: "waf-playground-target"
    version: "lot-09"
    enabled: true

  - id: juice-shop
    name: "OWASP Juice Shop"
    waf_vhost: "juice-shop"
    waf_backend_url: "http://juice-shop-protected:3000"
    baseline_url: "http://juice-shop-baseline:3000"
    tls_backend: false
    image: "bkimminich/juice-shop"
    version: "v17.1.1"
    enabled: true

  - id: disabled-target
    name: "Disabled"
    waf_vhost: "disabled"
    waf_backend_url: "http://disabled:8080"
    baseline_url: "http://disabled-baseline:8080"
    tls_backend: false
    image: "some-image"
    version: "1.0"
    enabled: false
"""


# ── Tests ─────────────────────────────────────────────────────────────────────

class TestTargetCatalogueLoad:
    def test_load_valid_catalogue(self, tmp_path):
        """Chargement d'un catalogue valide : 2 targets enabled + 1 disabled."""
        path = _write_yml(tmp_path, _VALID_YAML)
        cat = TargetCatalogue(path=path)
        assert cat.get("default") is not None
        assert cat.get("juice-shop") is not None
        assert cat.get("disabled-target") is not None

    def test_catalogue_absent_gives_empty_dict(self, tmp_path):
        """Si targets.yml est absent, le catalogue est vide (pas d'erreur)."""
        cat = TargetCatalogue(path=tmp_path / "nonexistent.yml")
        assert cat.get("default") is None
        assert cat.list_enabled() == []

    def test_list_enabled_returns_only_enabled(self, tmp_path):
        """list_enabled() ne retourne que les targets enabled: true."""
        path = _write_yml(tmp_path, _VALID_YAML)
        cat = TargetCatalogue(path=path)
        enabled = cat.list_enabled()
        ids = {t.id for t in enabled}
        assert "default" in ids
        assert "juice-shop" in ids
        assert "disabled-target" not in ids
        assert len(enabled) == 2

    def test_list_all_returns_all_targets(self, tmp_path):
        """list_all() retourne toutes les targets déclarées, y compris enabled=false."""
        path = _write_yml(tmp_path, _VALID_YAML)
        cat = TargetCatalogue(path=path)
        all_targets = cat.list_all()
        ids = {t.id for t in all_targets}
        assert "default" in ids
        assert "juice-shop" in ids
        assert "disabled-target" in ids
        assert len(all_targets) == 3

    def test_get_unknown_returns_none(self, tmp_path):
        """get() sur une target inconnue retourne None."""
        path = _write_yml(tmp_path, _VALID_YAML)
        cat = TargetCatalogue(path=path)
        assert cat.get("nonexistent") is None

    def test_target_entry_fields(self, tmp_path):
        """Les champs de TargetEntry sont correctement peuplés."""
        path = _write_yml(tmp_path, _VALID_YAML)
        cat = TargetCatalogue(path=path)
        t = cat.get("juice-shop")
        assert isinstance(t, TargetEntry)
        assert t.id == "juice-shop"
        assert t.name == "OWASP Juice Shop"
        assert t.waf_vhost == "juice-shop"
        assert t.waf_backend_url == "http://juice-shop-protected:3000"
        assert t.baseline_url == "http://juice-shop-baseline:3000"
        assert t.tls_backend is False
        assert t.enabled is True

    def test_allowed_baseline_urls_excludes_disabled(self, tmp_path):
        """allowed_baseline_urls() n'inclut que les targets enabled."""
        path = _write_yml(tmp_path, _VALID_YAML)
        cat = TargetCatalogue(path=path)
        urls = cat.allowed_baseline_urls()
        assert "http://target-baseline:8001" in urls
        assert "http://juice-shop-baseline:3000" in urls
        assert "http://disabled-baseline:8080" not in urls


class TestTargetCatalogueValidation:
    def test_reject_invalid_id_with_space(self, tmp_path):
        """Un id avec espace doit provoquer une ValueError au chargement."""
        yml = """
targets:
  - id: "invalid id"
    name: "Test"
    waf_vhost: "test"
    waf_backend_url: "http://test:8080"
    baseline_url: "http://test-base:8080"
    tls_backend: false
    enabled: true
"""
        path = _write_yml(tmp_path, yml)
        with pytest.raises(ValueError, match="id invalide"):
            TargetCatalogue(path=path)

    def test_reject_id_with_uppercase(self, tmp_path):
        """Un id en majuscules doit être rejeté."""
        yml = """
targets:
  - id: "InvalidId"
    name: "Test"
    waf_vhost: "test"
    waf_backend_url: "http://test:8080"
    baseline_url: "http://test-base:8080"
    tls_backend: false
    enabled: true
"""
        path = _write_yml(tmp_path, yml)
        with pytest.raises(ValueError, match="id invalide"):
            TargetCatalogue(path=path)

    def test_reject_waf_vhost_with_shell_meta(self, tmp_path):
        """Un waf_vhost contenant '$' doit être rejeté."""
        yml = """
targets:
  - id: "test"
    name: "Test"
    waf_vhost: "test$evil"
    waf_backend_url: "http://test:8080"
    baseline_url: "http://test-base:8080"
    tls_backend: false
    enabled: true
"""
        path = _write_yml(tmp_path, yml)
        with pytest.raises(ValueError, match="caractère interdit|waf_vhost invalide"):
            TargetCatalogue(path=path)

    def test_reject_waf_backend_url_without_scheme(self, tmp_path):
        """Une waf_backend_url sans schéma http(s):// doit être rejetée."""
        yml = """
targets:
  - id: "test"
    name: "Test"
    waf_vhost: "test"
    waf_backend_url: "test:8080"
    baseline_url: "http://test-base:8080"
    tls_backend: false
    enabled: true
"""
        path = _write_yml(tmp_path, yml)
        with pytest.raises(ValueError, match="http://|https://"):
            TargetCatalogue(path=path)

    def test_reject_baseline_url_without_scheme(self, tmp_path):
        """Une baseline_url sans schéma http(s):// doit être rejetée."""
        yml = """
targets:
  - id: "test"
    name: "Test"
    waf_vhost: "test"
    waf_backend_url: "http://test:8080"
    baseline_url: "test-base:8080"
    tls_backend: false
    enabled: true
"""
        path = _write_yml(tmp_path, yml)
        with pytest.raises(ValueError, match="http://|https://"):
            TargetCatalogue(path=path)

    def test_reject_shell_meta_in_backend_url(self, tmp_path):
        """Un waf_backend_url contenant ';' doit être rejeté."""
        yml = """
targets:
  - id: "test"
    name: "Test"
    waf_vhost: "test"
    waf_backend_url: "http://test;evil:8080"
    baseline_url: "http://test-base:8080"
    tls_backend: false
    enabled: true
"""
        path = _write_yml(tmp_path, yml)
        with pytest.raises(ValueError, match="caractère interdit"):
            TargetCatalogue(path=path)

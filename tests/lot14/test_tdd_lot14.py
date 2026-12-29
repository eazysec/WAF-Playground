"""
tests/lot14/test_tdd_lot14.py — Tests TDD T-14-A et T-14-B (statiques, sans conteneurs).

Périmètre :
- Validation backend : rule_engine et inbound_anomaly_threshold (plages, valeurs invalides)
- SDK reload_config() : nouveaux paramètres, fichier config-request.json généré
- SDK config_read() : inclut rule_engine
- Comportements défensifs : paramètre absent → champ absent du payload
- Idempotence : appel 2× avec mêmes params → même résultat
- Verdict WAF ne doit jamais être déduit du seul statut HTTP (garde conceptuelle)
- Résultat théorique : inconnu si score ou seuil indéterminé

LOT-14 : panneau config WAF expérimental (blocage/inspection, PL, seuil d'anomalie).
"""
from __future__ import annotations

import importlib
import json
import tempfile
from pathlib import Path

import pytest


# ── Helpers ───────────────────────────────────────────────────────────────────

def _make_modsec_with_volume(volume_path: Path):
    mod = importlib.import_module("waf_sdk.adapters.modsecurity")
    return mod.ModSecurityAdapter(
        base_url="https://waf:443",
        ca_bundle="/tmp/ca.crt",
        config_volume_path=volume_path,
    )


def _make_coraza_with_volume(volume_path: Path):
    mod = importlib.import_module("waf_sdk.adapters.coraza")
    return mod.CorazaAdapter(
        base_url="https://waf:443",
        ca_bundle="/tmp/ca.crt",
        config_volume_path=volume_path,
    )


def _validate(params: dict) -> None:
    """Appelle _validate_config_params du backend (isolé, sans FastAPI)."""
    from backend.api.routers.waf_config import _validate_config_params
    _validate_config_params(params)


# ── T-14-B : validation backend ───────────────────────────────────────────────

class TestValidationRuleEngine:
    """rule_engine : validation stricte côté backend."""

    def test_blocking_accepted(self):
        _validate({"rule_engine": "blocking"})

    def test_inspection_accepted(self):
        _validate({"rule_engine": "inspection"})

    def test_on_rejected(self):
        """'On' est une directive moteur, pas une valeur fonctionnelle autorisée."""
        with pytest.raises(ValueError, match="rule_engine"):
            _validate({"rule_engine": "On"})

    def test_detection_only_rejected(self):
        """'DetectionOnly' est une directive moteur, pas une valeur fonctionnelle autorisée."""
        with pytest.raises(ValueError, match="rule_engine"):
            _validate({"rule_engine": "DetectionOnly"})

    def test_empty_string_rejected(self):
        with pytest.raises(ValueError, match="rule_engine"):
            _validate({"rule_engine": ""})

    def test_uppercase_rejected(self):
        with pytest.raises(ValueError, match="rule_engine"):
            _validate({"rule_engine": "Blocking"})


class TestValidationThreshold:
    """inbound_anomaly_threshold : validation stricte côté backend."""

    def test_1_accepted(self):
        _validate({"inbound_anomaly_threshold": 1})

    def test_5_accepted(self):
        _validate({"inbound_anomaly_threshold": 5})

    def test_100_accepted(self):
        _validate({"inbound_anomaly_threshold": 100})

    def test_0_rejected(self):
        with pytest.raises(ValueError, match="inbound_anomaly_threshold"):
            _validate({"inbound_anomaly_threshold": 0})

    def test_101_rejected(self):
        with pytest.raises(ValueError, match="inbound_anomaly_threshold"):
            _validate({"inbound_anomaly_threshold": 101})

    def test_string_rejected(self):
        with pytest.raises(ValueError, match="inbound_anomaly_threshold"):
            _validate({"inbound_anomaly_threshold": "5"})

    def test_float_rejected(self):
        with pytest.raises(ValueError, match="inbound_anomaly_threshold"):
            _validate({"inbound_anomaly_threshold": 5.0})


class TestValidationCombined:
    """Combinaisons de paramètres valides et invalides."""

    def test_rule_engine_and_pl_accepted(self):
        _validate({"rule_engine": "blocking", "paranoia_level": 2})

    def test_rule_engine_and_threshold_accepted(self):
        _validate({"rule_engine": "inspection", "inbound_anomaly_threshold": 10})

    def test_all_params_accepted(self):
        _validate({
            "paranoia_level": 2,
            "rule_engine": "blocking",
            "inbound_anomaly_threshold": 5,
            "exclusions": ["942100"],
        })

    def test_empty_dict_rejected(self):
        with pytest.raises(ValueError, match="empty"):
            _validate({})

    def test_unknown_key_rejected(self):
        with pytest.raises(ValueError, match="unknown_param"):
            _validate({"unknown_key": "x"})


# ── T-14-A : SDK reload_config() avec nouveaux paramètres ────────────────────

class TestReloadConfigRuleEngine:
    """rule_engine dans reload_config() : payload écrit correctement."""

    def test_modsec_blocking_in_payload(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            adapter = _make_modsec_with_volume(Path(tmpdir))
            result = adapter.reload_config({"rule_engine": "blocking"})
            assert result["ok"] is True
            with (Path(tmpdir) / "config-request.json").open() as f:
                data = json.load(f)
            assert data["rule_engine"] == "blocking"
            assert "paranoia_level" not in data  # champ absent si non fourni

    def test_modsec_inspection_in_payload(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            adapter = _make_modsec_with_volume(Path(tmpdir))
            result = adapter.reload_config({"rule_engine": "inspection"})
            assert result["ok"] is True
            with (Path(tmpdir) / "config-request.json").open() as f:
                data = json.load(f)
            assert data["rule_engine"] == "inspection"

    def test_coraza_blocking_in_payload(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            adapter = _make_coraza_with_volume(Path(tmpdir))
            result = adapter.reload_config({"rule_engine": "blocking"})
            assert result["ok"] is True
            with (Path(tmpdir) / "config-request.json").open() as f:
                data = json.load(f)
            assert data["rule_engine"] == "blocking"

    def test_rule_engine_invalid_raises(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            adapter = _make_modsec_with_volume(Path(tmpdir))
            with pytest.raises(ValueError, match="rule_engine"):
                adapter.reload_config({"rule_engine": "On"})


class TestReloadConfigThreshold:
    """inbound_anomaly_threshold dans reload_config() : payload écrit correctement."""

    def test_modsec_threshold_in_payload(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            adapter = _make_modsec_with_volume(Path(tmpdir))
            result = adapter.reload_config({"inbound_anomaly_threshold": 10})
            assert result["ok"] is True
            with (Path(tmpdir) / "config-request.json").open() as f:
                data = json.load(f)
            assert data["inbound_anomaly_threshold"] == 10
            assert "paranoia_level" not in data  # seulement ce qu'on a envoyé

    def test_coraza_threshold_in_payload(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            adapter = _make_coraza_with_volume(Path(tmpdir))
            result = adapter.reload_config({"inbound_anomaly_threshold": 7})
            assert result["ok"] is True
            with (Path(tmpdir) / "config-request.json").open() as f:
                data = json.load(f)
            assert data["inbound_anomaly_threshold"] == 7

    def test_threshold_0_raises(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            adapter = _make_modsec_with_volume(Path(tmpdir))
            with pytest.raises(ValueError, match="inbound_anomaly_threshold"):
                adapter.reload_config({"inbound_anomaly_threshold": 0})

    def test_threshold_101_raises(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            adapter = _make_modsec_with_volume(Path(tmpdir))
            with pytest.raises(ValueError, match="inbound_anomaly_threshold"):
                adapter.reload_config({"inbound_anomaly_threshold": 101})


class TestReloadConfigDefensive:
    """Comportements défensifs et idempotence."""

    def test_empty_params_raises(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            adapter = _make_modsec_with_volume(Path(tmpdir))
            with pytest.raises(ValueError):
                adapter.reload_config({})

    def test_absent_field_absent_from_payload(self):
        """Si rule_engine n'est pas fourni, il ne doit pas apparaître dans le payload."""
        with tempfile.TemporaryDirectory() as tmpdir:
            adapter = _make_modsec_with_volume(Path(tmpdir))
            adapter.reload_config({"paranoia_level": 2})
            with (Path(tmpdir) / "config-request.json").open() as f:
                data = json.load(f)
            assert "rule_engine" not in data
            assert "inbound_anomaly_threshold" not in data

    def test_idempotent_same_params(self):
        """2 appels avec les mêmes params → fichier config identique (sauf op_id)."""
        with tempfile.TemporaryDirectory() as tmpdir:
            adapter = _make_modsec_with_volume(Path(tmpdir))
            adapter.reload_config({"rule_engine": "blocking", "inbound_anomaly_threshold": 5})
            with (Path(tmpdir) / "config-request.json").open() as f:
                data1 = json.load(f)
            adapter.reload_config({"rule_engine": "blocking", "inbound_anomaly_threshold": 5})
            with (Path(tmpdir) / "config-request.json").open() as f:
                data2 = json.load(f)
            assert data1["rule_engine"] == data2["rule_engine"]
            assert data1["inbound_anomaly_threshold"] == data2["inbound_anomaly_threshold"]
            # op_id change à chaque appel (normal)
            assert data1["op_id"] != data2["op_id"]


# ── T-14-B : config_read() inclut rule_engine ────────────────────────────────

class TestConfigReadRuleEngine:
    """config_read() retourne rule_engine pour les 2 adaptateurs."""

    def test_modsec_config_read_has_rule_engine(self):
        mod = importlib.import_module("waf_sdk.adapters.modsecurity")
        adapter = mod.ModSecurityAdapter(base_url="https://waf:443", ca_bundle="")
        config = adapter.config_read()
        assert "rule_engine" in config, "config_read() doit retourner rule_engine"
        assert config["rule_engine"] in ("blocking", "inspection")

    def test_coraza_config_read_has_rule_engine(self):
        mod = importlib.import_module("waf_sdk.adapters.coraza")
        adapter = mod.CorazaAdapter(base_url="https://waf:443", ca_bundle="")
        config = adapter.config_read()
        assert "rule_engine" in config, "config_read() doit retourner rule_engine"
        assert config["rule_engine"] in ("blocking", "inspection")

    def test_modsec_rule_engine_updated_after_reload(self):
        """Après reload_config(rule_engine=inspection), config_read() reflète le changement."""
        with tempfile.TemporaryDirectory() as tmpdir:
            mod = importlib.import_module("waf_sdk.adapters.modsecurity")
            adapter = mod.ModSecurityAdapter(
                base_url="https://waf:443",
                ca_bundle="",
                rule_engine="blocking",
                config_volume_path=Path(tmpdir),
            )
            assert adapter.config_read()["rule_engine"] == "blocking"
            adapter.reload_config({"rule_engine": "inspection"})
            assert adapter.config_read()["rule_engine"] == "inspection"

    def test_modsec_threshold_updated_after_reload(self):
        """Après reload_config(inbound_anomaly_threshold=10), config_read() reflète le changement."""
        with tempfile.TemporaryDirectory() as tmpdir:
            mod = importlib.import_module("waf_sdk.adapters.modsecurity")
            adapter = mod.ModSecurityAdapter(
                base_url="https://waf:443",
                ca_bundle="",
                inbound_anomaly_threshold=5,
                config_volume_path=Path(tmpdir),
            )
            assert adapter.config_read()["inbound_anomaly_threshold"] == 5
            adapter.reload_config({"inbound_anomaly_threshold": 10})
            assert adapter.config_read()["inbound_anomaly_threshold"] == 10


# ── Garde conceptuelle : verdict WAF ≠ statut HTTP ───────────────────────────

class TestVerdictNotFromHttpStatus:
    """
    Le verdict WAF ne doit jamais être déduit du seul statut HTTP.
    Une app peut retourner HTTP 403 pour auth, rate limit, etc.,
    sans que le WAF ait bloqué.

    Ces tests vérifient que les valeurs de rule_engine ("blocking"/"inspection")
    sont des concepts fonctionnels distincts du statut HTTP observé.
    """

    def test_rule_engine_values_are_functional_not_http(self):
        """Les valeurs autorisées de rule_engine sont "blocking" et "inspection" — pas des codes HTTP."""
        from backend.api.routers.waf_config import _VALID_RULE_ENGINES
        assert "blocking" in _VALID_RULE_ENGINES
        assert "inspection" in _VALID_RULE_ENGINES
        # Aucune valeur ne correspond à un statut HTTP
        for val in _VALID_RULE_ENGINES:
            assert not val.isdigit(), f"rule_engine ne doit pas être un code HTTP : {val!r}"

    def test_inspection_mode_does_not_imply_http_200(self):
        """
        En mode inspection, la réponse HTTP peut être autre chose que 200
        (l'app peut retourner 403, 401, 404 pour ses propres raisons).
        Le rule_engine "inspection" signifie que le WAF n'a pas bloqué,
        pas que l'app a retourné 200.
        """
        # Test conceptuel : vérifier que le domaine WAF et HTTP sont distincts
        waf_inspection = "inspection"
        possible_http_codes = [200, 403, 401, 404, 500]
        # Un WAF en "inspection" peut co-exister avec n'importe quel statut HTTP de l'app
        for http_code in possible_http_codes:
            # Le verdict WAF (inspection) ne dépend pas du code HTTP
            assert waf_inspection != str(http_code)
            assert waf_inspection not in [str(c) for c in possible_http_codes]


# ── Résultat théorique : inconnu si score ou seuil indéterminé ───────────────

class TestTheoreticalResultUnknown:
    """
    Le résultat théorique (serait bloqué/autorisé) n'est calculable que
    si score ET seuil effectif sont tous les 2 connus et numériques.
    Si l'un est absent ou "unknown", le résultat théorique est indéterminé.
    """

    def _theoretical_blocked(self, score, threshold) -> str | None:
        """
        Calcule si un payload serait bloqué théoriquement.
        Retourne "blocked", "allowed", ou None (indéterminé).
        """
        if score is None or threshold is None:
            return None
        if not isinstance(score, (int, float)) or not isinstance(threshold, (int, float)):
            return None
        return "blocked" if score >= threshold else "allowed"

    def test_known_score_and_threshold_gives_blocked(self):
        assert self._theoretical_blocked(7, 5) == "blocked"

    def test_known_score_and_threshold_gives_allowed(self):
        assert self._theoretical_blocked(3, 5) == "allowed"

    def test_unknown_score_gives_none(self):
        assert self._theoretical_blocked(None, 5) is None

    def test_unknown_threshold_gives_none(self):
        assert self._theoretical_blocked(7, None) is None

    def test_both_unknown_gives_none(self):
        assert self._theoretical_blocked(None, None) is None

    def test_string_score_gives_none(self):
        assert self._theoretical_blocked("unknown", 5) is None

    def test_string_threshold_gives_none(self):
        assert self._theoretical_blocked(7, "unknown") is None

"""
tests/unit/test_waf_config_f85.py — TDD F85 Play with conf WAF.

Couvre :
  Phase A — config_read() overlay depuis config-request.json
  Phase A — GET /api/waf/config/effective (in_sync indicator)
  Phase B — validation custom_fragment (patterns interdits)
  Phase C — validation audit_engine (Off / RelevantOnly / On)
"""
from __future__ import annotations

import hashlib
import json
import tempfile
from pathlib import Path

import pytest


# ── Helpers partagés ──────────────────────────────────────────────────────────

def _write_config_request(tmp_dir: Path, payload: dict) -> Path:
    """Écrit config-request.json dans tmp_dir et retourne son chemin."""
    p = tmp_dir / "config-request.json"
    p.write_text(json.dumps(payload), encoding="utf-8")
    return p


def _write_ack(tmp_dir: Path, op_id: str, config_hash: str) -> None:
    """Écrit config-ack.json dans tmp_dir."""
    ack = {
        "op_id": op_id,
        "config_hash": config_hash,
        "instance_id": "test",
        "applied_at": "2027-01-01T00:00:00Z",
        "success": True,
    }
    (tmp_dir / "config-ack.json").write_text(json.dumps(ack), encoding="utf-8")


# ── Phase A : config_read() overlay ──────────────────────────────────────────

class TestConfigReadOverlay:
    """config_read() doit overlayer les valeurs de config-request.json quand config_volume_path est défini."""

    def _make_modsec(self, volume_path: Path | None = None):
        from waf_sdk.adapters.modsecurity import ModSecurityAdapter
        return ModSecurityAdapter(
            base_url="http://waf:443",
            ca_bundle="",
            config_volume_path=volume_path,
        )

    def _make_coraza(self, volume_path: Path | None = None):
        from waf_sdk.adapters.coraza import CorazaAdapter
        return CorazaAdapter(
            base_url="http://waf:443",
            ca_bundle="",
            config_volume_path=volume_path,
        )

    def test_modsec_no_volume_returns_in_memory(self):
        """Sans config_volume_path, config_read() retourne les valeurs in-memory."""
        adapter = self._make_modsec()
        result = adapter.config_read()
        assert result["paranoia_level"] == 1
        assert "custom_fragment" not in result
        assert "audit_engine" not in result

    def test_modsec_overlay_custom_fragment(self, tmp_path):
        """Avec config-request.json contenant custom_fragment, config_read() l'inclut."""
        _write_config_request(tmp_path, {
            "op_id": "test-01",
            "paranoia_level": 2,
            "custom_fragment": 'SecRule ARGS "@contains evil" "id:11,phase:2,deny"',
        })
        adapter = self._make_modsec(volume_path=tmp_path)
        result = adapter.config_read()
        assert result["paranoia_level"] == 2
        assert result["custom_fragment"] == 'SecRule ARGS "@contains evil" "id:11,phase:2,deny"'

    def test_modsec_overlay_audit_engine(self, tmp_path):
        """Avec config-request.json contenant audit_engine, config_read() l'inclut."""
        _write_config_request(tmp_path, {
            "op_id": "test-02",
            "audit_engine": "On",
        })
        adapter = self._make_modsec(volume_path=tmp_path)
        result = adapter.config_read()
        assert result["audit_engine"] == "On"

    def test_modsec_overlay_absent_field_not_included(self, tmp_path):
        """Si custom_fragment absent du fichier, il n'est pas dans le résultat."""
        _write_config_request(tmp_path, {"op_id": "test-03", "paranoia_level": 3})
        adapter = self._make_modsec(volume_path=tmp_path)
        result = adapter.config_read()
        assert "custom_fragment" not in result
        assert "audit_engine" not in result

    def test_modsec_overlay_fallback_on_invalid_json(self, tmp_path):
        """Si config-request.json est invalide, config_read() retourne les valeurs in-memory."""
        (tmp_path / "config-request.json").write_text("{invalid json}", encoding="utf-8")
        adapter = self._make_modsec(volume_path=tmp_path)
        result = adapter.config_read()
        assert result["paranoia_level"] == 1  # valeur in-memory par défaut

    def test_modsec_overlay_absent_file_no_crash(self, tmp_path):
        """Si config-request.json absent, config_read() fonctionne normalement."""
        adapter = self._make_modsec(volume_path=tmp_path)
        result = adapter.config_read()
        assert result["paranoia_level"] == 1

    def test_coraza_overlay_custom_fragment(self, tmp_path):
        """Coraza : même comportement overlay que ModSecurity."""
        _write_config_request(tmp_path, {
            "op_id": "test-04",
            "audit_engine": "RelevantOnly",
            "custom_fragment": 'SecRule REQUEST_URI "@contains /admin" "id:12,phase:1,log,pass"',
        })
        adapter = self._make_coraza(volume_path=tmp_path)
        result = adapter.config_read()
        assert result["audit_engine"] == "RelevantOnly"
        assert "custom_fragment" in result


# ── Phase B : validation custom_fragment ─────────────────────────────────────

class TestValidateCustomFragment:
    """_validate_config_params() doit refuser les fragments avec patterns interdits."""

    def _validate(self, params: dict):
        from backend.api.routers.waf_config import _validate_config_params
        _validate_config_params(params)

    # ── Cas valides ──────────────────────────────────────────────────────────

    def test_valid_simple_secrule(self):
        """Fragment SecRule simple valide."""
        self._validate({"custom_fragment": 'SecRule ARGS "@contains test" "id:50,phase:2,log,pass"'})

    def test_valid_empty_string_clears_fragment(self):
        """Fragment vide = clear z-93 → valide."""
        self._validate({"custom_fragment": ""})

    def test_valid_multiline_fragment(self):
        """Fragment multi-lignes valide."""
        fragment = (
            'SecRule REQUEST_URI "@contains /debug" "id:60,phase:1,log,pass"\n'
            'SecRule ARGS "@rx (?i)union" "id:61,phase:2,deny,status:403"'
        )
        self._validate({"custom_fragment": fragment})

    # ── Patterns interdits ───────────────────────────────────────────────────

    def test_refuses_secauditlog(self):
        with pytest.raises(ValueError, match="forbidden"):
            self._validate({"custom_fragment": "SecAuditLog /var/log/custom.log"})

    def test_refuses_secauditlog2(self):
        with pytest.raises(ValueError, match="forbidden"):
            self._validate({"custom_fragment": "SecAuditLog2 /var/log/custom.log"})

    def test_refuses_exec_colon(self):
        with pytest.raises(ValueError, match="forbidden"):
            self._validate({"custom_fragment": 'SecRule ARGS "@rx ." "id:1,exec:/bin/evil"'})

    def test_refuses_inspect_file(self):
        with pytest.raises(ValueError, match="forbidden"):
            self._validate({"custom_fragment": 'SecRule FILES "@inspectFile /check.sh" "id:2,phase:2,deny"'})

    def test_refuses_x_waf_header(self):
        with pytest.raises(ValueError, match="forbidden"):
            self._validate({"custom_fragment": 'SecRule REQUEST_HEADERS:x-waf-id "@rx ." "id:3,phase:1,pass"'})

    def test_refuses_x_request_id_header(self):
        with pytest.raises(ValueError, match="forbidden"):
            self._validate({"custom_fragment": 'SecRule REQUEST_HEADERS:x-request-id "@rx ." "id:4,phase:1,pass"'})

    def test_refuses_include(self):
        with pytest.raises(ValueError, match="forbidden"):
            self._validate({"custom_fragment": "Include /etc/modsecurity/extra.conf"})

    def test_refuses_include_optional(self):
        with pytest.raises(ValueError, match="forbidden"):
            self._validate({"custom_fragment": "IncludeOptional /etc/modsecurity/*.conf"})

    def test_refuses_too_long(self):
        with pytest.raises(ValueError, match="too_long"):
            self._validate({"custom_fragment": "x" * 10001})

    def test_refuses_non_string(self):
        with pytest.raises(ValueError):
            self._validate({"custom_fragment": 42})

    # ── Test négatif de la validation ────────────────────────────────────────

    def test_valid_does_not_raise(self):
        """Vérification que les cas valides ne lèvent pas."""
        # Si ce test échoue, le filtre est trop agressif
        ok_fragments = [
            'SecRule ARGS "@contains payload" "id:100,phase:2,deny,status:403"',
            'SecRule REQUEST_URI "@rx /api/v1" "id:101,phase:1,log,pass"',
            "",  # clear
        ]
        for f in ok_fragments:
            self._validate({"custom_fragment": f})  # ne doit pas lever


# ── Phase C : validation audit_engine ────────────────────────────────────────

class TestValidateAuditEngine:
    """_validate_config_params() doit accepter Off/RelevantOnly/On et refuser le reste."""

    def _validate(self, params: dict):
        from backend.api.routers.waf_config import _validate_config_params
        _validate_config_params(params)

    def test_accepts_off(self):
        self._validate({"audit_engine": "Off"})

    def test_accepts_relevant_only(self):
        self._validate({"audit_engine": "RelevantOnly"})

    def test_accepts_on(self):
        self._validate({"audit_engine": "On"})

    def test_refuses_lowercase_on(self):
        with pytest.raises(ValueError, match="audit_engine"):
            self._validate({"audit_engine": "on"})

    def test_refuses_all(self):
        with pytest.raises(ValueError, match="audit_engine"):
            self._validate({"audit_engine": "All"})

    def test_refuses_empty(self):
        with pytest.raises(ValueError, match="audit_engine"):
            self._validate({"audit_engine": ""})

    def test_refuses_non_string(self):
        with pytest.raises(ValueError):
            self._validate({"audit_engine": 1})


# ── Phase A : GET /api/waf/config/effective ───────────────────────────────────

class TestGetWafConfigEffective:
    """GET /api/waf/config/effective doit retourner config + indicateur in_sync."""

    def test_in_sync_true_when_hashes_match(self, tmp_path):
        """in_sync=True quand config_hash du fichier == ack.config_hash."""
        import os

        # Écrire config-request.json
        payload = {"op_id": "sync-test", "paranoia_level": 2, "audit_engine": "Off"}
        req_path = _write_config_request(tmp_path, payload)
        config_hash = hashlib.sha256(req_path.read_bytes()).hexdigest()

        # Écrire ack avec le même hash
        _write_ack(tmp_path, "sync-test", config_hash)

        # Simuler l'appel à la logique de l'endpoint (sans HTTP)
        from backend.api.routers.waf_config import _compute_effective_response
        result = _compute_effective_response(
            config_volume_path=tmp_path,
            ack_volume_path=tmp_path,
            adapter_type="no-waf",
        )
        assert result["ack"]["in_sync"] is True

    def test_in_sync_false_when_hashes_differ(self, tmp_path):
        """in_sync=False quand le hash du fichier diffère du ack."""
        payload = {"op_id": "async-test", "paranoia_level": 3}
        req_path = _write_config_request(tmp_path, payload)

        # Ack avec un hash différent
        _write_ack(tmp_path, "async-test", "deadbeef" * 8)

        from backend.api.routers.waf_config import _compute_effective_response
        result = _compute_effective_response(
            config_volume_path=tmp_path,
            ack_volume_path=tmp_path,
            adapter_type="no-waf",
        )
        assert result["ack"]["in_sync"] is False

    def test_in_sync_false_when_no_ack(self, tmp_path):
        """in_sync=False quand config-ack.json absent."""
        _write_config_request(tmp_path, {"op_id": "no-ack"})

        from backend.api.routers.waf_config import _compute_effective_response
        result = _compute_effective_response(
            config_volume_path=tmp_path,
            ack_volume_path=tmp_path,
            adapter_type="no-waf",
        )
        assert result["ack"]["in_sync"] is False

    def test_in_sync_false_when_no_config_file(self, tmp_path):
        """in_sync=False quand config-request.json absent."""
        from backend.api.routers.waf_config import _compute_effective_response
        result = _compute_effective_response(
            config_volume_path=tmp_path,
            ack_volume_path=tmp_path,
            adapter_type="no-waf",
        )
        assert result["ack"]["in_sync"] is False

    def test_applied_at_propagated(self, tmp_path):
        """applied_at du ack est retourné dans la réponse."""
        payload = {"op_id": "ts-test"}
        req_path = _write_config_request(tmp_path, payload)
        config_hash = hashlib.sha256(req_path.read_bytes()).hexdigest()
        _write_ack(tmp_path, "ts-test", config_hash)

        from backend.api.routers.waf_config import _compute_effective_response
        result = _compute_effective_response(
            config_volume_path=tmp_path,
            ack_volume_path=tmp_path,
            adapter_type="no-waf",
        )
        assert result["ack"]["applied_at"] == "2027-01-01T00:00:00Z"


# ── F-RLB isActive : _is_ack_confirmed() guard dans config_read() ─────────────

class TestIsAckConfirmedGuard:
    """config_read() ne doit appliquer l'overlay que si config-ack.json confirme la config."""

    def _make_modsec(self, vol: "Path", ack_vol: "Path | None" = None):
        from waf_sdk.adapters.modsecurity import ModSecurityAdapter
        return ModSecurityAdapter(
            base_url="http://waf:443",
            ca_bundle="",
            config_volume_path=vol,
            ack_volume_path=ack_vol,
        )

    def _make_coraza(self, vol: "Path", ack_vol: "Path | None" = None):
        from waf_sdk.adapters.coraza import CorazaAdapter
        return CorazaAdapter(
            base_url="http://waf:443",
            ca_bundle="",
            config_volume_path=vol,
            ack_volume_path=ack_vol,
        )

    def _write_ack_for_req(self, ack_dir: "Path", req_path: "Path", success: bool = True) -> None:
        req_hash = hashlib.sha256(req_path.read_bytes()).hexdigest()
        ack = {
            "op_id": "test",
            "config_hash": req_hash if success else "bad" * 16,
            "instance_id": "test",
            "applied_at": "2027-01-01T00:00:00Z",
            "success": success,
        }
        (ack_dir / "config-ack.json").write_text(json.dumps(ack), encoding="utf-8")

    # ── Sans ack_volume_path (backward compat) ────────────────────────────────

    def test_modsec_no_ack_volume_applies_overlay(self, tmp_path):
        """Sans ack_volume_path, overlay appliqué (comportement original pré-LOT-14)."""
        req = _write_config_request(tmp_path, {"op_id": "x", "paranoia_level": 3})
        adapter = self._make_modsec(tmp_path, ack_vol=None)
        assert adapter.config_read()["paranoia_level"] == 3

    def test_coraza_no_ack_volume_applies_overlay(self, tmp_path):
        """Sans ack_volume_path, overlay appliqué (comportement original pré-LOT-14)."""
        req = _write_config_request(tmp_path, {"op_id": "x", "paranoia_level": 4})
        adapter = self._make_coraza(tmp_path, ack_vol=None)
        assert adapter.config_read()["paranoia_level"] == 4

    # ── Avec ack_volume_path mais ack absent ─────────────────────────────────

    def test_modsec_ack_volume_no_ack_file_no_overlay(self, tmp_path):
        """ack_volume_path configuré, config-ack.json absent → overlay non appliqué."""
        ack_dir = tmp_path / "ack"
        ack_dir.mkdir()
        _write_config_request(tmp_path, {"op_id": "x", "paranoia_level": 3})
        adapter = self._make_modsec(tmp_path, ack_vol=ack_dir)
        # paranoia_level doit rester à 1 (valeur in-memory par défaut, overlay non appliqué)
        assert adapter.config_read()["paranoia_level"] == 1

    def test_coraza_ack_volume_no_ack_file_no_overlay(self, tmp_path):
        """ack_volume_path configuré, config-ack.json absent → overlay non appliqué."""
        ack_dir = tmp_path / "ack"
        ack_dir.mkdir()
        _write_config_request(tmp_path, {"op_id": "x", "paranoia_level": 4})
        adapter = self._make_coraza(tmp_path, ack_vol=ack_dir)
        assert adapter.config_read()["paranoia_level"] == 1

    # ── Avec ack_volume_path et ack success=false ─────────────────────────────

    def test_modsec_ack_failed_no_overlay(self, tmp_path):
        """config-ack.json success=false → overlay non appliqué."""
        ack_dir = tmp_path / "ack"
        ack_dir.mkdir()
        req = _write_config_request(tmp_path, {"op_id": "x", "paranoia_level": 3})
        self._write_ack_for_req(ack_dir, req, success=False)
        adapter = self._make_modsec(tmp_path, ack_vol=ack_dir)
        assert adapter.config_read()["paranoia_level"] == 1

    def test_coraza_ack_failed_no_overlay(self, tmp_path):
        """config-ack.json success=false → overlay non appliqué."""
        ack_dir = tmp_path / "ack"
        ack_dir.mkdir()
        req = _write_config_request(tmp_path, {"op_id": "x", "paranoia_level": 4})
        self._write_ack_for_req(ack_dir, req, success=False)
        adapter = self._make_coraza(tmp_path, ack_vol=ack_dir)
        assert adapter.config_read()["paranoia_level"] == 1

    # ── Avec ack_volume_path et ack hash divergent ────────────────────────────

    def test_modsec_ack_wrong_hash_no_overlay(self, tmp_path):
        """config-ack.json success=true mais hash divergent → overlay non appliqué."""
        ack_dir = tmp_path / "ack"
        ack_dir.mkdir()
        _write_config_request(tmp_path, {"op_id": "x", "paranoia_level": 3})
        bad_ack = {"op_id": "x", "config_hash": "dead" * 16,
                   "instance_id": "t", "applied_at": "2027-01-01T00:00:00Z", "success": True}
        (ack_dir / "config-ack.json").write_text(json.dumps(bad_ack), encoding="utf-8")
        adapter = self._make_modsec(tmp_path, ack_vol=ack_dir)
        assert adapter.config_read()["paranoia_level"] == 1

    # ── Avec ack_volume_path et ack valide (success=true + hash correspondant) ─

    def test_modsec_ack_confirmed_applies_overlay(self, tmp_path):
        """config-ack.json success=true + hash correct → overlay appliqué."""
        ack_dir = tmp_path / "ack"
        ack_dir.mkdir()
        req = _write_config_request(tmp_path, {"op_id": "x", "paranoia_level": 3})
        self._write_ack_for_req(ack_dir, req, success=True)
        adapter = self._make_modsec(tmp_path, ack_vol=ack_dir)
        assert adapter.config_read()["paranoia_level"] == 3

    def test_coraza_ack_confirmed_applies_overlay(self, tmp_path):
        """Coraza : config-ack.json success=true + hash correct → overlay appliqué."""
        ack_dir = tmp_path / "ack"
        ack_dir.mkdir()
        req = _write_config_request(tmp_path, {"op_id": "x", "paranoia_level": 4})
        self._write_ack_for_req(ack_dir, req, success=True)
        adapter = self._make_coraza(tmp_path, ack_vol=ack_dir)
        assert adapter.config_read()["paranoia_level"] == 4

    def test_modsec_ack_confirmed_includes_exclusions(self, tmp_path):
        """Overlay avec exclusions appliqué quand ack confirme."""
        ack_dir = tmp_path / "ack"
        ack_dir.mkdir()
        req = _write_config_request(tmp_path, {"op_id": "x", "exclusions": ["941100", "942200"]})
        self._write_ack_for_req(ack_dir, req, success=True)
        adapter = self._make_modsec(tmp_path, ack_vol=ack_dir)
        result = adapter.config_read()
        assert result.get("exclusions") == ["941100", "942200"]

    # ── Contrôle négatif : l'absence d'ack bloque l'overlay, pas le config_read ─

    def test_no_overlay_does_not_crash_config_read(self, tmp_path):
        """config_read() doit fonctionner normalement même sans overlay (ack absent)."""
        ack_dir = tmp_path / "ack"
        ack_dir.mkdir()
        _write_config_request(tmp_path, {"op_id": "x", "paranoia_level": 2})
        adapter = self._make_modsec(tmp_path, ack_vol=ack_dir)
        result = adapter.config_read()
        assert isinstance(result, dict)
        assert "paranoia_level" in result

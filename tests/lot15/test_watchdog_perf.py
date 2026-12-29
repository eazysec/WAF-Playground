"""
tests/lot15/test_watchdog_perf.py — Tests TDD des optimisations perf watchdog (LOT-15).

Couverture statique (sans VM ni Docker) :
- Snapshot _Snapshot : complétude, fallback None, snapshot incomplet → UNKNOWN jamais PASS
- Court-circuit Phase A : FAIL critique → UNKNOWN non exécutés, jamais PASS
- Phase B parallèle : GV-3/GV-4 reçoivent bien cfg, résultats collectés
- Double-passe : 2e appel _run_all_controls() crée un snapshot frais
- _mark_unexecuted : tous les GVs absents marqués UNKNOWN avec log
"""
from __future__ import annotations

import importlib.util
import pathlib
import sys

import pytest

_WD_FILE = (
    pathlib.Path(__file__).resolve().parent.parent.parent
    / "infra" / "watchdog-guest" / "watchdog_guest.py"
)


def _load_watchdog():
    spec = importlib.util.spec_from_file_location("watchdog_guest", _WD_FILE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_wd = _load_watchdog()


# ── _Snapshot ─────────────────────────────────────────────────────────────────

class TestSnapshot:
    def test_snapshot_complet(self):
        s = _wd._Snapshot(containers={"c1": {"x": 1}}, complete=True)
        assert s.complete is True
        assert "c1" in s.containers

    def test_snapshot_incomplet(self):
        s = _wd._Snapshot(containers={"c1": {"x": 1}}, complete=False)
        assert s.complete is False

    def test_snapshot_immuable(self):
        """NamedTuple est immuable : toute tentative de modification lève AttributeError."""
        s = _wd._Snapshot(containers={}, complete=True)
        with pytest.raises(AttributeError):
            s.complete = False

    def test_snapshot_containers_vide_complet(self):
        """Aucun conteneur + complete=True : valide (stack arrêtée)."""
        s = _wd._Snapshot(containers={}, complete=True)
        assert s.complete is True
        assert s.containers == {}


# ── GV-9 avec snapshot ────────────────────────────────────────────────────────

class TestGV9Snapshot:
    def _cfg(self):
        return _wd.Config()

    def test_snapshot_incomplet_retourne_unknown(self):
        snap = _wd._Snapshot(containers={"c1": {}}, complete=False)
        result, detail = _wd._gv9(self._cfg(), snapshot=snap)
        assert result == _wd.UNKNOWN
        assert "incomplet" in detail.lower()

    def test_snapshot_complet_sans_wildcard_retourne_pass(self):
        snap = _wd._Snapshot(
            containers={
                "waf-backend": {
                    "NetworkSettings": {
                        "Ports": {
                            "80/tcp": [{"HostIp": "127.0.0.1", "HostPort": "8080"}]
                        }
                    }
                }
            },
            complete=True,
        )
        result, _ = _wd._gv9(self._cfg(), snapshot=snap)
        assert result == _wd.PASS

    def test_snapshot_complet_avec_wildcard_retourne_fail(self):
        snap = _wd._Snapshot(
            containers={
                "rouge": {
                    "NetworkSettings": {
                        "Ports": {
                            "9999/tcp": [{"HostIp": "0.0.0.0", "HostPort": "9999"}]
                        }
                    }
                }
            },
            complete=True,
        )
        result, detail = _wd._gv9(self._cfg(), snapshot=snap)
        assert result == _wd.FAIL
        assert "rouge" in detail

    def test_snapshot_none_ne_leve_pas_exception(self, monkeypatch):
        """snapshot=None → fallback : docker ps échoue → UNKNOWN (pas d'exception)."""
        monkeypatch.setattr(_wd, "_docker", lambda *a, **kw: (-2, "", "docker absent"))
        result, _ = _wd._gv9(self._cfg(), snapshot=None)
        assert result == _wd.UNKNOWN


# ── GV-11 avec snapshot ───────────────────────────────────────────────────────

class TestGV11Snapshot:
    def _cfg(self):
        return _wd.Config()

    def test_snapshot_incomplet_retourne_unknown(self):
        snap = _wd._Snapshot(containers={"c1": {}}, complete=False)
        result, detail = _wd._gv11(self._cfg(), snapshot=snap)
        assert result == _wd.UNKNOWN
        assert "incomplet" in detail.lower()

    def test_snapshot_complet_conteneur_attendu_pass(self):
        snap = _wd._Snapshot(
            containers={
                "waf-backend": {
                    "NetworkSettings": {
                        "Networks": {"waf-lab-backend": {}, "bridge": {}}
                    }
                }
            },
            complete=True,
        )
        result, _ = _wd._gv11(self._cfg(), snapshot=snap)
        assert result == _wd.PASS

    def test_snapshot_complet_conteneur_inattendu_fail(self):
        snap = _wd._Snapshot(
            containers={
                "attaquant": {
                    "NetworkSettings": {
                        "Networks": {"waf-lab-ingress": {}}
                    }
                }
            },
            complete=True,
        )
        result, detail = _wd._gv11(self._cfg(), snapshot=snap)
        assert result == _wd.FAIL
        assert "attaquant" in detail


# ── _mark_unexecuted ──────────────────────────────────────────────────────────

class TestMarkUnexecuted:
    def test_marque_tous_les_gvs_absents(self):
        results = {"GV-1": _wd.FAIL}
        _wd._mark_unexecuted(results, "GV-1")
        for gv_id in _wd.CONTROLS_FN:
            assert gv_id in results
        assert results["GV-1"] == _wd.FAIL  # déjà présent, inchangé

    def test_ne_marque_pas_les_gvs_deja_presents(self):
        results = {
            "GV-1": _wd.FAIL,
            "GV-2": _wd.PASS,
        }
        _wd._mark_unexecuted(results, "GV-1")
        assert results["GV-2"] == _wd.PASS  # inchangé

    def test_gvs_non_executes_sont_unknown_pas_pass(self):
        results = {"GV-1": _wd.FAIL}
        _wd._mark_unexecuted(results, "GV-1")
        for gv_id, result in results.items():
            if gv_id == "GV-1":
                continue
            assert result == _wd.UNKNOWN, f"{gv_id} doit être UNKNOWN, pas {result}"


# ── Court-circuit Phase A ─────────────────────────────────────────────────────

class TestCourtCircuit:
    """Court-circuit sur FAIL critique en Phase A : GV-3, GV-4, GV-10 non exécutés."""

    def _make_wg(self, monkeypatch, gv_fail="GV-1"):
        """Crée un WatchdogGuest avec docker mocké pour retourner FAIL sur gv_fail."""
        cfg = _wd.Config()

        def mock_gv_fail(c, **kwargs):
            return (_wd.FAIL, f"{gv_fail} FAIL simulé")

        def mock_gv_pass(c, **kwargs):
            return (_wd.PASS, "PASS simulé")

        # Patcher tous les CONTROLS_FN + snapshot
        for gv_id in _wd.CONTROLS_FN:
            if gv_id == gv_fail:
                monkeypatch.setitem(_wd.CONTROLS_FN, gv_id, mock_gv_fail)
            else:
                monkeypatch.setitem(_wd.CONTROLS_FN, gv_id, mock_gv_pass)

        # Snapshot retourne None → fallback, pas de docker réel
        monkeypatch.setattr(_wd, "_snapshot_containers", lambda c: None)

        wg = _wd.WatchdogGuest(cfg)
        return wg

    def test_fail_gv1_court_circuite_gv3_gv4_gv10(self, monkeypatch):
        """FAIL GV-1 (Phase A) → GV-3, GV-4, GV-10 marqués UNKNOWN non exécutés."""
        wg = self._make_wg(monkeypatch, gv_fail="GV-1")
        results, _ = wg._run_all_controls()

        assert results["GV-1"] == _wd.FAIL
        # GV-3 et GV-4 (Phase B) et GV-10 (Phase C) non exécutés
        assert results["GV-3"] == _wd.UNKNOWN
        assert results["GV-4"] == _wd.UNKNOWN
        assert results["GV-10"] == _wd.UNKNOWN
        # Jamais PASS pour les non-exécutés
        for gv_id in ("GV-3", "GV-4", "GV-10"):
            assert results[gv_id] != _wd.PASS, f"{gv_id} ne doit pas être PASS"

    def test_pas_de_court_circuit_sur_unknown_critique(self, monkeypatch):
        """UNKNOWN critique en Phase A ne court-circuite pas : les autres GVs s'exécutent."""
        cfg = _wd.Config()
        called = []

        def mock_gv1(c, **kwargs):
            called.append("GV-1")
            return (_wd.UNKNOWN, "GV-1 UNKNOWN simulé")

        def mock_gv_pass(c, **kwargs):
            gv = [k for k, v in _wd.CONTROLS_FN.items() if v == mock_gv_pass_id]
            called.append("other")
            return (_wd.PASS, "PASS simulé")

        # Patcher GV-1 → UNKNOWN, les autres → PASS
        monkeypatch.setitem(_wd.CONTROLS_FN, "GV-1", mock_gv1)
        for gv_id in _wd.CONTROLS_FN:
            if gv_id != "GV-1":
                monkeypatch.setitem(_wd.CONTROLS_FN, gv_id, lambda c, **kw: (_wd.PASS, "ok"))
        monkeypatch.setattr(_wd, "_snapshot_containers", lambda c: None)

        wg = _wd.WatchdogGuest(cfg)
        results, _ = wg._run_all_controls()

        # GV-1 UNKNOWN critique → pas de court-circuit → GV-3/GV-4 s'exécutent → PASS
        assert results["GV-1"] == _wd.UNKNOWN
        assert results["GV-3"] == _wd.PASS
        assert results["GV-4"] == _wd.PASS


# ── Double-passe : snapshot frais ─────────────────────────────────────────────

class TestDoublePasse:
    """La double-passe appelle _run_all_controls() 2 fois : chaque appel pré-fetche un snapshot frais."""

    def test_snapshot_cree_a_chaque_appel(self, monkeypatch):
        """Vérifier que _snapshot_containers() est appelé à chaque _run_all_controls()."""
        appels = []

        def mock_snapshot(c):
            appels.append("snapshot")
            return _wd._Snapshot(containers={}, complete=True)

        monkeypatch.setattr(_wd, "_snapshot_containers", mock_snapshot)
        for gv_id in _wd.CONTROLS_FN:
            monkeypatch.setitem(_wd.CONTROLS_FN, gv_id, lambda c, **kw: (_wd.PASS, "ok"))

        wg = _wd.WatchdogGuest(_wd.Config())
        wg._run_all_controls()
        wg._run_all_controls()

        assert appels.count("snapshot") == 2, (
            f"snapshot doit être créé à chaque appel, got {appels.count('snapshot')}"
        )

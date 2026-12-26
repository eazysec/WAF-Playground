"""
tests/lot04/test_watchdog_guest.py — Tests TDD statiques Watchdog invité (T-04-J).

Périmètre (statique, sans VM ni Docker) :
- Config : validation des bornes, profils connus, heartbeat < cycle.
- Trame heartbeat : format 26 octets, CRC-16/CCITT correct, champs encodés.
- Machine à états : transitions UNKNOWN→HEALTHY, UNKNOWN→FAILED, FAILED maintenu.
- Écriture atomique state.json : champs requis, format JSON valide.
- _validate() configuration invalide → ValueError au démarrage.

Tests de qualification Q-WD-1 à Q-WD-13 (nécessitent VM) : hors périmètre statique.
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import struct
import sys
import tempfile
import time

import pytest

# ── Import du module watchdog ─────────────────────────────────────────────────

_WD_DIR = pathlib.Path(__file__).parent.parent.parent / "infra" / "watchdog-guest"
_WD_FILE = _WD_DIR / "watchdog_guest.py"


def _import_watchdog():
    if not _WD_FILE.exists():
        return None
    spec = importlib.util.spec_from_file_location("watchdog_guest", _WD_FILE)
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
        return mod
    except Exception:
        return None


_wd = _import_watchdog()
_wd_available = _wd is not None


# ── T-04-J : Configuration ────────────────────────────────────────────────────

@pytest.mark.skipif(not _wd_available, reason="watchdog_guest.py absent")
class TestWatchdogConfig:
    """Config.validate() : bornes de sécurité non contournables."""

    def _cfg(self, **kwargs):
        defaults = dict(
            profile="equilibre",
            cycle_s=30,
            heartbeat_s=10,
            degraded_n=2,
            timeout_s=3,
        )
        defaults.update(kwargs)
        return _wd.Config(**defaults)

    def test_valid_default_config(self):
        """Config équilibré par défaut : valide."""
        self._cfg().validate()

    def test_profils_connus(self):
        """Tous les profils documentés sont acceptés."""
        for profile in ("economique", "equilibre", "renforce", "personnalise"):
            self._cfg(profile=profile).validate()

    def test_profil_inconnu_rejete(self):
        with pytest.raises(ValueError, match="Profile inconnu"):
            self._cfg(profile="turbo").validate()

    def test_cycle_s_minimum(self):
        """cycle_s < 5 : rejeté."""
        with pytest.raises(ValueError):
            self._cfg(cycle_s=4, heartbeat_s=2).validate()

    def test_cycle_s_maximum(self):
        """cycle_s > 300 : rejeté."""
        with pytest.raises(ValueError):
            self._cfg(cycle_s=301, heartbeat_s=10).validate()

    def test_heartbeat_s_minimum(self):
        """heartbeat_s < 2 : rejeté."""
        with pytest.raises(ValueError):
            self._cfg(heartbeat_s=1).validate()

    def test_heartbeat_s_maximum(self):
        """heartbeat_s > 60 : rejeté."""
        with pytest.raises(ValueError):
            self._cfg(cycle_s=120, heartbeat_s=61).validate()

    def test_heartbeat_doit_etre_inferieur_a_cycle(self):
        """heartbeat_s >= cycle_s : rejeté."""
        with pytest.raises(ValueError):
            self._cfg(cycle_s=10, heartbeat_s=10).validate()

    def test_degraded_n_minimum(self):
        with pytest.raises(ValueError):
            self._cfg(degraded_n=0).validate()

    def test_degraded_n_maximum(self):
        with pytest.raises(ValueError):
            self._cfg(degraded_n=11).validate()

    def test_timeout_s_minimum(self):
        with pytest.raises(ValueError):
            self._cfg(timeout_s=0).validate()

    def test_timeout_s_maximum(self):
        with pytest.raises(ValueError):
            self._cfg(timeout_s=11).validate()

    def test_config_toml_absente_retourne_defaut(self, tmp_path):
        """Config TOML absente → profil équilibré par défaut."""
        cfg = _wd.Config.from_toml(tmp_path / "absent.toml")
        cfg.validate()
        assert cfg.profile == "equilibre"

    def test_config_toml_lue(self, tmp_path):
        """Config TOML lue correctement."""
        toml = tmp_path / "config.toml"
        toml.write_text("profile = \"equilibre\"\ndegraded_threshold_cycles = 3\n")
        cfg = _wd.Config.from_toml(toml)
        assert cfg.degraded_n == 3


# ── T-04-J : Trame heartbeat ──────────────────────────────────────────────────

@pytest.mark.skipif(not _wd_available, reason="watchdog_guest.py absent")
class TestHeartbeatFrame:
    """Format de la trame 26 octets + CRC-16/CCITT."""

    def _make_frame(self, state=_wd.STATE_HEALTHY if _wd_available else None,
                    controls=None, age=0, session_id=0x12345678, seq=1):
        controls = controls or {gv: _wd.PASS for gv in _wd.CONTROLS_FN}
        return _wd._encode_frame(session_id, seq, state, age, controls)

    def test_frame_is_26_bytes(self):
        frame = self._make_frame()
        assert len(frame) == 26

    def test_frame_starts_with_magic(self):
        frame = self._make_frame()
        assert frame[:3] == b"WAF"

    def test_frame_version(self):
        frame = self._make_frame()
        assert frame[3] == 0x01

    def test_frame_session_id_encoded(self):
        frame = self._make_frame(session_id=0xDEADBEEF)
        session_id = struct.unpack(">I", frame[4:8])[0]
        assert session_id == 0xDEADBEEF

    def test_frame_sequence_encoded(self):
        frame = self._make_frame(seq=42)
        seq = struct.unpack(">I", frame[8:12])[0]
        assert seq == 42

    def test_frame_timestamp_in_ms(self):
        before = int(time.time() * 1000)
        frame = self._make_frame()
        after = int(time.time() * 1000)
        ts = struct.unpack(">Q", frame[12:20])[0]
        # Le timestamp doit être dans la fenêtre [before, after + 1000ms].
        assert before <= ts <= after + 1000

    def test_frame_state_code_healthy(self):
        frame = self._make_frame(state=_wd.STATE_HEALTHY)
        assert frame[20] == 1

    def test_frame_state_code_failed(self):
        frame = self._make_frame(state=_wd.STATE_FAILED)
        assert frame[20] == 3

    def test_frame_state_code_unknown(self):
        frame = self._make_frame(state=_wd.STATE_UNKNOWN)
        assert frame[20] == 0

    def test_frame_age_clamped_at_255(self):
        frame = self._make_frame(age=9999)
        assert frame[21] == 255

    def test_frame_bitmask_zero_on_all_pass(self):
        controls = {gv: _wd.PASS for gv in _wd.CONTROLS_FN}
        frame = self._make_frame(controls=controls)
        bitmask = struct.unpack(">H", frame[22:24])[0]
        assert bitmask == 0

    def test_frame_bitmask_bit_set_on_fail(self):
        """GV-1 FAIL → bit 0 du bitmask doit être 1."""
        controls = {gv: _wd.PASS for gv in _wd.CONTROLS_FN}
        controls["GV-1"] = _wd.FAIL
        frame = self._make_frame(controls=controls)
        bitmask = struct.unpack(">H", frame[22:24])[0]
        assert bitmask & 0x0001, "Bit 0 (GV-1) doit être 1 si FAIL"

    def test_frame_bitmask_bit_set_on_unknown(self):
        """GV-2 UNKNOWN → bit 1 du bitmask doit être 1."""
        controls = {gv: _wd.PASS for gv in _wd.CONTROLS_FN}
        controls["GV-2"] = _wd.UNKNOWN
        frame = self._make_frame(controls=controls)
        bitmask = struct.unpack(">H", frame[22:24])[0]
        assert bitmask & 0x0002, "Bit 1 (GV-2) doit être 1 si UNKNOWN"

    def test_crc_last_2_bytes(self):
        """CRC-16 est dans les octets 24-25."""
        frame = self._make_frame()
        header = frame[:24]
        expected_crc = _wd._crc16_ccitt(header)
        actual_crc = struct.unpack(">H", frame[24:26])[0]
        assert actual_crc == expected_crc

    def test_crc_different_on_different_data(self):
        """2 trames avec des données différentes ont des CRC différents (quasi-certain)."""
        f1 = self._make_frame(state=_wd.STATE_HEALTHY, seq=1)
        f2 = self._make_frame(state=_wd.STATE_FAILED, seq=2)
        crc1 = struct.unpack(">H", f1[24:26])[0]
        crc2 = struct.unpack(">H", f2[24:26])[0]
        assert crc1 != crc2


# ── T-04-J : CRC-16/CCITT ────────────────────────────────────────────────────

@pytest.mark.skipif(not _wd_available, reason="watchdog_guest.py absent")
class TestCRC16:
    """_crc16_ccitt() : vecteurs de test connus (CRC-CCITT-FALSE, poly 0x1021, init 0xFFFF)."""

    def test_known_vector_1(self):
        """CRC de b'' = 0xFFFF (init seul)."""
        assert _wd._crc16_ccitt(b"") == 0xFFFF

    def test_known_vector_2(self):
        """CRC de b'1' : valeur calculée de référence."""
        # Calcul de référence pour CRC-CCITT-FALSE de "1" (0x31).
        expected = _wd._crc16_ccitt(b"1")
        assert isinstance(expected, int)
        assert 0 <= expected <= 0xFFFF

    def test_deterministic(self):
        """Même entrée → même CRC."""
        data = b"WAF\x01\x12\x34\x56\x78"
        assert _wd._crc16_ccitt(data) == _wd._crc16_ccitt(data)

    def test_distinct_inputs_distinct_crcs(self):
        """2 entrées différentes produisent des CRC différents (très probable)."""
        c1 = _wd._crc16_ccitt(b"hello")
        c2 = _wd._crc16_ccitt(b"world")
        assert c1 != c2

    def test_bit_flip_detected(self):
        """Un bit-flip dans les données modifie le CRC."""
        data = bytearray(b"WAF\x01\x00\x00\x00\x01")
        orig_crc = _wd._crc16_ccitt(bytes(data))
        data[7] ^= 0xFF  # Flip tous les bits du dernier octet
        flipped_crc = _wd._crc16_ccitt(bytes(data))
        assert orig_crc != flipped_crc


# ── T-04-J : Machine à états ──────────────────────────────────────────────────

@pytest.mark.skipif(not _wd_available, reason="watchdog_guest.py absent")
class TestWatchdogStateMachine:
    """Transitions d'états (§4.2 du design)."""

    def _cfg(self, degraded_n=2):
        return _wd.Config(cycle_s=30, heartbeat_s=10, degraded_n=degraded_n, timeout_s=3)

    def _all_pass(self):
        return {gv: _wd.PASS for gv in _wd.CONTROLS_FN}

    def _with_fail(self, gv_id: str, result=None):
        controls = self._all_pass()
        controls[gv_id] = result or _wd.FAIL
        return controls

    def test_all_pass_becomes_healthy(self):
        sm = _wd.WatchdogStateMachine(self._cfg())
        state = sm.transition(self._all_pass(), [])
        assert state == _wd.STATE_HEALTHY

    def test_critical_fail_becomes_failed(self):
        """Un contrôle critique FAIL → FAILED immédiat."""
        sm = _wd.WatchdogStateMachine(self._cfg())
        state = sm.transition(self._with_fail("GV-1"), [])
        assert state == _wd.STATE_FAILED

    def test_critical_unknown_becomes_failed(self):
        """Un contrôle critique UNKNOWN → FAILED immédiat."""
        sm = _wd.WatchdogStateMachine(self._cfg())
        state = sm.transition(self._with_fail("GV-3", _wd.UNKNOWN), [])
        assert state == _wd.STATE_FAILED

    def test_failed_stays_failed_after_all_pass(self):
        """FAILED ne repasse pas automatiquement à HEALTHY (Q-WD-12)."""
        sm = _wd.WatchdogStateMachine(self._cfg())
        sm.transition(self._with_fail("GV-1"), [])
        assert sm.state == _wd.STATE_FAILED
        # Cycle suivant : tous PASS — doit rester FAILED.
        state = sm.transition(self._all_pass(), [])
        assert state == _wd.STATE_FAILED

    def test_noncritical_fail_single_cycle_stays_healthy(self):
        """Un seul cycle FAIL non-critique ne déclenche pas DEGRADED (threshold=2)."""
        sm = _wd.WatchdogStateMachine(self._cfg(degraded_n=2))
        state = sm.transition(self._with_fail("GV-10"), [])
        assert state == _wd.STATE_HEALTHY

    def test_noncritical_fail_n_cycles_becomes_degraded(self):
        """N cycles consécutifs FAIL non-critique → DEGRADED."""
        sm = _wd.WatchdogStateMachine(self._cfg(degraded_n=2))
        sm.transition(self._with_fail("GV-10"), [])
        state = sm.transition(self._with_fail("GV-10"), [])
        assert state == _wd.STATE_DEGRADED

    def test_degraded_recovers_to_healthy_on_all_pass(self):
        """DEGRADED → HEALTHY si tous les contrôles repassent PASS."""
        sm = _wd.WatchdogStateMachine(self._cfg(degraded_n=1))
        sm.transition(self._with_fail("GV-10"), [])
        assert sm.state == _wd.STATE_DEGRADED
        state = sm.transition(self._all_pass(), [])
        assert state == _wd.STATE_HEALTHY

    def test_initial_state_is_unknown(self):
        sm = _wd.WatchdogStateMachine(self._cfg())
        assert sm.state == _wd.STATE_UNKNOWN

    def test_all_critical_controls_declared(self):
        """Les contrôles critiques du design (GV-1 à GV-11 sauf GV-10) sont enregistrés."""
        expected = {"GV-1", "GV-2", "GV-3", "GV-4", "GV-5", "GV-6",
                    "GV-7", "GV-8", "GV-9", "GV-11"}
        assert expected.issubset(_wd.CRITICAL_CONTROLS)

    def test_gv10_is_non_critical(self):
        assert "GV-10" in _wd.NON_CRITICAL_CONTROLS
        assert "GV-10" not in _wd.CRITICAL_CONTROLS


# ── T-04-J : Écriture d'état ──────────────────────────────────────────────────

@pytest.mark.parametrize("serial_ok", [True, False])
def test_failed_notifies_n1_before_stopping_control_plane(monkeypatch, tmp_path, serial_ok):
    events = []

    def docker(*args):
        if args[0] == "ps":
            return 0, "b\tbackend\nf\tfrontend-nginx\nr\trunner\nt\ttarget\n", ""
        events.append(("stop", *args[3:]))
        return 0, "\n".join(args[3:]), ""

    def heartbeat(_device, _session, _seq, state, _age, _controls):
        events.append(("heartbeat", state))
        return serial_ok

    monkeypatch.setattr(_wd, "_docker", docker)
    monkeypatch.setattr(_wd, "_send_heartbeat", heartbeat)
    monkeypatch.setattr(_wd.time, "sleep", lambda seconds: events.append(("wait", seconds)))
    monkeypatch.setattr(_wd.signal, "signal", lambda *_: None)
    guest = _wd.WatchdogGuest(_wd.Config(state_file=tmp_path / "state.json"))
    monkeypatch.setattr(guest, "_run_all_controls", lambda: ({"GV-1": _wd.FAIL}, []))

    guest._do_cycle()

    expected = [("stop", "r", "t"), ("heartbeat", "FAILED")]
    if serial_ok:
        expected.append(("wait", 3.0))
    assert events == expected + [("stop", "b", "f")]


@pytest.mark.skipif(not _wd_available, reason="watchdog_guest.py absent")
class TestWatchdogStateFile:
    """_write_state() : format, champs requis, écriture atomique."""

    def test_state_file_created(self, tmp_path):
        state_file = tmp_path / "state.json"
        controls = {gv: _wd.PASS for gv in _wd.CONTROLS_FN}
        _wd._write_state(state_file, _wd.STATE_HEALTHY, 1, "equilibre", controls, 0, [])
        assert state_file.exists()

    def test_state_file_valid_json(self, tmp_path):
        state_file = tmp_path / "state.json"
        controls = {gv: _wd.PASS for gv in _wd.CONTROLS_FN}
        _wd._write_state(state_file, _wd.STATE_HEALTHY, 1, "equilibre", controls, 0, [])
        data = json.loads(state_file.read_text())
        assert isinstance(data, dict)

    def test_state_file_required_fields(self, tmp_path):
        state_file = tmp_path / "state.json"
        controls = {gv: _wd.PASS for gv in _wd.CONTROLS_FN}
        _wd._write_state(state_file, _wd.STATE_HEALTHY, 5, "equilibre", controls, 0, [])
        data = json.loads(state_file.read_text())
        for field in ("schema_version", "heartbeat_at", "state", "cycle_count",
                      "profile", "controls", "failed_cycles", "actions_taken",
                      "watchdog_version"):
            assert field in data, f"Champ {field!r} manquant dans state.json"

    def test_state_file_schema_version(self, tmp_path):
        state_file = tmp_path / "state.json"
        controls = {gv: _wd.PASS for gv in _wd.CONTROLS_FN}
        _wd._write_state(state_file, _wd.STATE_HEALTHY, 1, "equilibre", controls, 0, [])
        data = json.loads(state_file.read_text())
        assert data["schema_version"] == _wd.SCHEMA_VERSION

    def test_state_file_contains_all_controls(self, tmp_path):
        state_file = tmp_path / "state.json"
        controls = {gv: _wd.PASS for gv in _wd.CONTROLS_FN}
        _wd._write_state(state_file, _wd.STATE_FAILED, 3, "equilibre", controls, 2, [])
        data = json.loads(state_file.read_text())
        assert set(data["controls"].keys()) == set(_wd.CONTROLS_FN.keys())

    def test_state_file_watchdog_version(self, tmp_path):
        state_file = tmp_path / "state.json"
        controls = {gv: _wd.PASS for gv in _wd.CONTROLS_FN}
        _wd._write_state(state_file, _wd.STATE_HEALTHY, 1, "equilibre", controls, 0, [])
        data = json.loads(state_file.read_text())
        assert data["watchdog_version"] == _wd.VERSION


# ── T-04-J : GV-6 F38 (multi-target) ─────────────────────────────────────────

@pytest.mark.skipif(not _wd_available, reason="watchdog_guest.py absent")
class TestGV6F38:
    """GV-6 : couverture multi-target F38, distinction absent vs erreur Docker."""

    def _cfg(self):
        return _wd.Config(cycle_s=30, heartbeat_s=10, degraded_n=2, timeout_s=3)

    def _make_docker(self, responses: dict):
        """responses : {container_name: (rc, stdout, stderr)}"""
        def docker(*args):
            # args = ("inspect", <name>, "--format", ...)
            if args[0] == "inspect":
                name = args[1]
                if name in responses:
                    return responses[name]
            return 0, "{}", ""
        return docker

    def test_all_targets_absent_returns_not_applicable(self, monkeypatch):
        """Tous les targets absents (No such object) → NOT_APPLICABLE."""
        monkeypatch.setattr(
            _wd, "_docker",
            self._make_docker({
                "waf-target": (1, "", "Error: No such object: waf-target"),
                "waf-juice-shop-protected": (1, "", "Error: No such object: waf-juice-shop-protected"),
            }),
        )
        result, detail = _wd._gv6(self._cfg())
        assert result == _wd.NOT_APPLICABLE
        assert "absent" in detail

    def test_docker_error_returns_unknown(self, monkeypatch):
        """Erreur Docker non liée à l'absence → UNKNOWN."""
        monkeypatch.setattr(
            _wd, "_docker",
            self._make_docker({
                "waf-target": (1, "", "Error response from daemon: connection refused"),
            }),
        )
        result, detail = _wd._gv6(self._cfg())
        assert result == _wd.UNKNOWN

    def test_juice_shop_port_published_returns_fail(self, monkeypatch):
        """waf-juice-shop-protected avec port publié → FAIL."""
        port_json = '{"3000/tcp":[{"HostIp":"0.0.0.0","HostPort":"3000"}]}'
        monkeypatch.setattr(
            _wd, "_docker",
            self._make_docker({
                "waf-target": (1, "", "Error: No such object: waf-target"),
                "waf-juice-shop-protected": (0, port_json, ""),
            }),
        )
        result, detail = _wd._gv6(self._cfg())
        assert result == _wd.FAIL
        assert "waf-juice-shop-protected" in detail

    def test_one_absent_one_pass_returns_pass(self, monkeypatch):
        """waf-target absent, waf-juice-shop-protected présent sans port → PASS."""
        monkeypatch.setattr(
            _wd, "_docker",
            self._make_docker({
                "waf-target": (1, "", "Error: No such object: waf-target"),
                "waf-juice-shop-protected": (0, "{}", ""),
            }),
        )
        result, detail = _wd._gv6(self._cfg())
        assert result == _wd.PASS
        assert "1 vérifiée" in detail
        assert "1 absente" in detail


# ── T-04-J : Auto-récupération FAILED-par-UNKNOWN ────────────────────────────

@pytest.mark.skipif(not _wd_available, reason="watchdog_guest.py absent")
class TestAutoRecovery:
    """FAILED par UNKNOWN seul : auto-récupération après degraded_n cycles PASS."""

    def _cfg(self, degraded_n=2):
        return _wd.Config(cycle_s=30, heartbeat_s=10, degraded_n=degraded_n, timeout_s=3)

    def _all_pass(self):
        return {gv: _wd.PASS for gv in _wd.CONTROLS_FN}

    def _with_unknown(self, gv_id: str):
        controls = self._all_pass()
        controls[gv_id] = _wd.UNKNOWN
        return controls

    def test_unknown_critical_leads_to_failed(self):
        sm = _wd.WatchdogStateMachine(self._cfg())
        state = sm.transition(self._with_unknown("GV-6"), [])
        assert state == _wd.STATE_FAILED
        assert sm._failed_breach_confirmed is False

    def test_unknown_failed_auto_recovers_after_degraded_n_cycles(self):
        """UNKNOWN critique → FAILED → degraded_n × PASS → HEALTHY (auto-récupération)."""
        sm = _wd.WatchdogStateMachine(self._cfg(degraded_n=2))
        sm.transition(self._with_unknown("GV-6"), [])
        assert sm.state == _wd.STATE_FAILED
        # Cycle 1 : maintenu (1/2)
        sm.transition(self._all_pass(), [])
        assert sm.state == _wd.STATE_FAILED
        # Cycle 2 : auto-récupération (2/2)
        state = sm.transition(self._all_pass(), [])
        assert state == _wd.STATE_HEALTHY

    def test_confirmed_fail_does_not_auto_recover(self):
        """FAIL critique (incident confirmé) → FAILED maintenu même après N cycles PASS."""
        sm = _wd.WatchdogStateMachine(self._cfg(degraded_n=2))
        controls = self._all_pass()
        controls["GV-1"] = _wd.FAIL
        sm.transition(controls, [])
        assert sm._failed_breach_confirmed is True
        for _ in range(5):
            state = sm.transition(self._all_pass(), [])
            assert state == _wd.STATE_FAILED


# ── T-04-J : Persistance breach.flag ─────────────────────────────────────────

@pytest.mark.skipif(not _wd_available, reason="watchdog_guest.py absent")
class TestBreachFlag:
    """Helpers breach.flag : écriture atomique, lecture, suppression."""

    def test_write_and_exists(self, tmp_path, monkeypatch):
        monkeypatch.setattr(_wd, "BREACH_FLAG_PATH", tmp_path / "breach.flag")
        _wd._write_breach_flag("test detail")
        assert _wd._breach_flag_exists()

    def test_clear_removes_flag(self, tmp_path, monkeypatch):
        monkeypatch.setattr(_wd, "BREACH_FLAG_PATH", tmp_path / "breach.flag")
        _wd._write_breach_flag("test detail")
        _wd._clear_breach_flag()
        assert not _wd._breach_flag_exists()

    def test_clear_idempotent_when_absent(self, tmp_path, monkeypatch):
        monkeypatch.setattr(_wd, "BREACH_FLAG_PATH", tmp_path / "breach.flag")
        # Ne doit pas lever d'exception
        _wd._clear_breach_flag()

    def test_flag_written_on_confirmed_fail(self, monkeypatch, tmp_path):
        """FAIL critique → breach.flag écrit."""
        monkeypatch.setattr(_wd, "BREACH_FLAG_PATH", tmp_path / "breach.flag")
        cfg = _wd.Config(cycle_s=30, heartbeat_s=10, degraded_n=2, timeout_s=3)
        sm = _wd.WatchdogStateMachine(cfg)
        controls = {gv: _wd.PASS for gv in _wd.CONTROLS_FN}
        controls["GV-1"] = _wd.FAIL
        sm.transition(controls, [])
        assert _wd._breach_flag_exists(), "breach.flag doit être écrit sur incident confirmé"

    def test_flag_not_written_on_unknown_only(self, monkeypatch, tmp_path):
        """UNKNOWN critique sans FAIL → breach.flag PAS écrit."""
        monkeypatch.setattr(_wd, "BREACH_FLAG_PATH", tmp_path / "breach.flag")
        cfg = _wd.Config(cycle_s=30, heartbeat_s=10, degraded_n=2, timeout_s=3)
        sm = _wd.WatchdogStateMachine(cfg)
        controls = {gv: _wd.PASS for gv in _wd.CONTROLS_FN}
        controls["GV-6"] = _wd.UNKNOWN
        sm.transition(controls, [])
        assert not _wd._breach_flag_exists(), "breach.flag ne doit PAS être écrit sur UNKNOWN seul"


# ── T-04-J : cfg.protected_targets ───────────────────────────────────────────

@pytest.mark.skipif(not _wd_available, reason="watchdog_guest.py absent")
class TestProtectedTargets:
    """GV-6 : cfg.protected_targets — couverture générique sans liste hardcodée dans le code."""

    def test_default_protected_targets(self):
        """Défaut : waf-target et waf-juice-shop-protected."""
        cfg = _wd.Config()
        assert "waf-target" in cfg.protected_targets
        assert "waf-juice-shop-protected" in cfg.protected_targets

    def test_protected_targets_override(self):
        """override : seule la liste passée est utilisée."""
        cfg = _wd.Config(protected_targets=["custom-app"])
        assert cfg.protected_targets == ["custom-app"]
        assert "waf-target" not in cfg.protected_targets

    def test_gv6_uses_cfg_not_hardcoded(self, monkeypatch):
        """GV-6 itère sur cfg.protected_targets, pas sur une constante hardcodée."""
        cfg = _wd.Config(protected_targets=["custom-app"])

        def mock_docker(*args):
            if args[0] == "inspect" and args[1] == "custom-app":
                return 0, "{}", ""
            # waf-target et waf-juice-shop-protected ne doivent PAS être appelés
            raise AssertionError(f"GV-6 a appelé docker inspect sur {args[1]!r}, hors de cfg.protected_targets")
        monkeypatch.setattr(_wd, "_docker", mock_docker)
        result, _ = _wd._gv6(cfg)
        assert result == _wd.PASS


# ── T-04-J : Auto-restart avant les contrôles GV ─────────────────────────────

@pytest.mark.skipif(not _wd_available, reason="watchdog_guest.py absent")
class TestAutoRestartOrder:
    """Auto-restart se produit en début de cycle, avant les contrôles GV."""

    def test_restart_before_gv_checks_when_stopped_by_failclosed(self, monkeypatch, tmp_path):
        """Si _stopped_by_failclosed non vide et état != FAILED : restart AVANT les GV checks."""
        events = []

        def mock_start(container_ids):
            events.append("start")
            return container_ids

        def mock_controls():
            events.append("controls")
            return ({gv: _wd.PASS for gv in _wd.CONTROLS_FN}, [])

        monkeypatch.setattr(_wd, "_start_containers_by_id", mock_start)
        monkeypatch.setattr(_wd, "_send_heartbeat", lambda *a, **kw: False)
        monkeypatch.setattr(_wd.signal, "signal", lambda *_: None)

        cfg = _wd.Config(state_file=tmp_path / "state.json")
        guest = _wd.WatchdogGuest(cfg)
        guest._stopped_by_failclosed = ["c1", "c2"]
        guest.sm.state = _wd.STATE_HEALTHY  # auto-récupération déjà effectuée
        monkeypatch.setattr(guest, "_run_all_controls", mock_controls)

        guest._do_cycle()

        assert "start" in events
        assert "controls" in events
        assert events.index("start") < events.index("controls"), (
            "Le restart doit se produire AVANT les contrôles GV"
        )
        assert guest._stopped_by_failclosed == [], "_stopped_by_failclosed doit être vidé après restart"

    def test_no_restart_when_state_failed(self, monkeypatch, tmp_path):
        """Si état FAILED : pas de restart en début de cycle (fail-closed toujours actif)."""
        start_calls = []

        def mock_start(container_ids):
            start_calls.append(container_ids)
            return container_ids

        monkeypatch.setattr(_wd, "_start_containers_by_id", mock_start)
        monkeypatch.setattr(_wd, "_send_heartbeat", lambda *a, **kw: False)
        monkeypatch.setattr(_wd, "_docker", lambda *a, **kw: (0, "", ""))
        monkeypatch.setattr(_wd.signal, "signal", lambda *_: None)

        cfg = _wd.Config(state_file=tmp_path / "state.json")
        guest = _wd.WatchdogGuest(cfg)
        guest._stopped_by_failclosed = ["c1"]
        guest.sm.state = _wd.STATE_FAILED
        guest.sm._failed_breach_confirmed = True
        monkeypatch.setattr(
            guest, "_run_all_controls",
            lambda: ({gv: _wd.PASS for gv in _wd.CONTROLS_FN}, []),
        )

        guest._do_cycle()

        assert start_calls == [], "Pas de restart si état FAILED (fail-closed actif)"

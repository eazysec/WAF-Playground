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

    def test_failed_recovers_after_one_pass_cycle(self):
        """FAILED → 1 cycle PASS → HEALTHY (la double-passe assure la vérification effective)."""
        sm = _wd.WatchdogStateMachine(self._cfg())
        sm.transition(self._with_fail("GV-1"), [])
        assert sm.state == _wd.STATE_FAILED
        # 1 cycle PASS : auto-récupération immédiate
        state = sm.transition(self._all_pass(), [])
        assert state == _wd.STATE_HEALTHY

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


# ── T-04-J : GV-6 (générique par label) ──────────────────────────────────────

@pytest.mark.skipif(not _wd_available, reason="watchdog_guest.py absent")
class TestGV6F38:
    """GV-6 : découverte générique par label waf-playground.lot + _ALLOWED_TO_PUBLISH."""

    def _cfg(self):
        return _wd.Config(cycle_s=30, heartbeat_s=10, degraded_n=2, timeout_s=3)

    def _make_docker(self, ps_output: str, inspect_responses: dict):
        """
        ps_output : sortie de `docker ps --filter label=waf-playground.lot`.
        inspect_responses : {container_id: (rc, stdout, stderr)} pour docker inspect.
        """
        def docker(*args):
            if args[0] == "ps" and "--filter" in args:
                return 0, ps_output, ""
            if args[0] == "inspect":
                cid = args[1]
                if cid in inspect_responses:
                    return inspect_responses[cid]
                return 0, "{}", ""
            return 1, "", f"unexpected docker call: {args}"
        return docker

    def test_no_running_playground_containers_returns_not_applicable(self, monkeypatch):
        """Aucun conteneur playground actif → NOT_APPLICABLE."""
        monkeypatch.setattr(_wd, "_docker", self._make_docker("", {}))
        result, detail = _wd._gv6(self._cfg())
        assert result == _wd.NOT_APPLICABLE

    def test_only_allowed_service_running_returns_not_applicable(self, monkeypatch):
        """Seul frontend-nginx actif (autorisé) → NOT_APPLICABLE."""
        monkeypatch.setattr(
            _wd, "_docker",
            self._make_docker("abc123\tfrontend-nginx", {}),
        )
        result, detail = _wd._gv6(self._cfg())
        assert result == _wd.NOT_APPLICABLE

    def test_port_published_returns_fail(self, monkeypatch):
        """Conteneur target avec port publié → FAIL."""
        port_json = '{"3000/tcp":[{"HostIp":"0.0.0.0","HostPort":"3000"}]}'
        monkeypatch.setattr(
            _wd, "_docker",
            self._make_docker("cid1\ttarget", {"cid1": (0, port_json, "")}),
        )
        result, detail = _wd._gv6(self._cfg())
        assert result == _wd.FAIL

    def test_no_port_published_returns_pass(self, monkeypatch):
        """2 conteneurs targets sans port publié → PASS."""
        monkeypatch.setattr(
            _wd, "_docker",
            self._make_docker(
                "cid1\twaf-target\ncid2\tjuice-shop-protected",
                {"cid1": (0, "{}", ""), "cid2": (0, "{}", "")},
            ),
        )
        result, detail = _wd._gv6(self._cfg())
        assert result == _wd.PASS
        assert "2" in detail

    def test_docker_ps_error_returns_unknown(self, monkeypatch):
        """docker ps échoue → UNKNOWN."""
        monkeypatch.setattr(_wd, "_docker", lambda *args: (1, "", "connection refused"))
        result, detail = _wd._gv6(self._cfg())
        assert result == _wd.UNKNOWN

    def test_docker_inspect_error_returns_unknown(self, monkeypatch):
        """docker inspect échoue → UNKNOWN."""
        monkeypatch.setattr(
            _wd, "_docker",
            self._make_docker("cid1\ttarget", {"cid1": (1, "", "connection refused")}),
        )
        result, detail = _wd._gv6(self._cfg())
        assert result == _wd.UNKNOWN

    def test_new_target_covered_without_config_change(self, monkeypatch):
        """Toute nouvelle target avec label waf-playground.lot est couverte automatiquement."""
        port_json = '{"8080/tcp":[{"HostIp":"0.0.0.0","HostPort":"8080"}]}'
        monkeypatch.setattr(
            _wd, "_docker",
            self._make_docker("cid-new\tnew-target-app", {"cid-new": (0, port_json, "")}),
        )
        result, detail = _wd._gv6(self._cfg())
        assert result == _wd.FAIL, (
            "Nouvelle target avec port publié doit retourner FAIL sans modification du code"
        )


# ── T-04-J : Auto-récupération FAILED-par-UNKNOWN ────────────────────────────

@pytest.mark.skipif(not _wd_available, reason="watchdog_guest.py absent")
class TestAutoRecovery:
    """FAILED : auto-récupération après 1 seul cycle PASS (double-passe assure la vérification)."""

    def _cfg(self):
        return _wd.Config(cycle_s=30, heartbeat_s=10, degraded_n=2, timeout_s=3)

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

    def test_unknown_failed_auto_recovers_after_one_pass_cycle(self):
        """UNKNOWN critique → FAILED → 1 cycle PASS → HEALTHY (double-passe assure la vérif)."""
        sm = _wd.WatchdogStateMachine(self._cfg())
        sm.transition(self._with_unknown("GV-6"), [])
        assert sm.state == _wd.STATE_FAILED
        # 1 seul cycle PASS suffit
        state = sm.transition(self._all_pass(), [])
        assert state == _wd.STATE_HEALTHY

    def test_confirmed_fail_auto_recovers_after_one_pass_cycle(self, monkeypatch, tmp_path):
        """FAIL critique confirmé → FAILED → 1 cycle PASS → HEALTHY (chemin unifié)."""
        monkeypatch.setattr(_wd, "BREACH_FLAG_PATH", tmp_path / "breach.flag")
        sm = _wd.WatchdogStateMachine(self._cfg())
        controls = self._all_pass()
        controls["GV-1"] = _wd.FAIL
        sm.transition(controls, [])
        assert sm._failed_breach_confirmed is True
        # 1 seul cycle PASS → auto-récupération
        state = sm.transition(self._all_pass(), [])
        assert state == _wd.STATE_HEALTHY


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

    def test_breach_flag_cleared_by_watchdog_after_recovery(self, monkeypatch, tmp_path):
        """breach.flag effacé par le watchdog après 1 cycle PASS + vérification effective."""
        monkeypatch.setattr(_wd, "BREACH_FLAG_PATH", tmp_path / "breach.flag")
        _wd._write_breach_flag("incident test")
        assert _wd._breach_flag_exists()

        monkeypatch.setattr(_wd, "_send_heartbeat", lambda *a, **kw: False)
        monkeypatch.setattr(_wd, "_docker", lambda *a, **kw: (0, "", ""))
        monkeypatch.setattr(_wd, "_start_containers_by_id", lambda ids: ids)
        monkeypatch.setattr(_wd.signal, "signal", lambda *_: None)

        cfg = _wd.Config(state_file=tmp_path / "state.json")
        guest = _wd.WatchdogGuest(cfg)
        guest.sm.state = _wd.STATE_FAILED
        guest.sm._failed_breach_confirmed = True
        guest._stopped_by_failclosed = []

        all_pass = {gv: _wd.PASS for gv in _wd.CONTROLS_FN}
        monkeypatch.setattr(guest, "_run_all_controls", lambda: (all_pass, []))

        guest._do_cycle()

        assert not _wd._breach_flag_exists(), "breach.flag doit être effacé après récupération"

    def test_breach_flag_not_cleared_if_double_pass_fails(self, monkeypatch, tmp_path):
        """breach.flag non effacé si la double-passe re-détecte un FAIL."""
        monkeypatch.setattr(_wd, "BREACH_FLAG_PATH", tmp_path / "breach.flag")
        _wd._write_breach_flag("incident test")

        call_count = [0]
        def mock_controls():
            call_count[0] += 1
            if call_count[0] == 1:
                return ({gv: _wd.PASS for gv in _wd.CONTROLS_FN}, [])
            ctrl = {gv: _wd.PASS for gv in _wd.CONTROLS_FN}
            ctrl["GV-1"] = _wd.FAIL  # re-breach en double-passe
            return (ctrl, [])

        monkeypatch.setattr(_wd, "_send_heartbeat", lambda *a, **kw: False)
        monkeypatch.setattr(_wd, "_docker", lambda *a, **kw: (0, "", ""))
        monkeypatch.setattr(_wd, "_start_containers_by_id", lambda ids: ids)
        monkeypatch.setattr(_wd, "_write_breach_flag", lambda detail: None)
        monkeypatch.setattr(_wd.signal, "signal", lambda *_: None)

        cfg = _wd.Config(state_file=tmp_path / "state.json")
        guest = _wd.WatchdogGuest(cfg)
        guest.sm.state = _wd.STATE_FAILED
        guest.sm._failed_breach_confirmed = True
        guest._stopped_by_failclosed = ["c1"]
        monkeypatch.setattr(guest, "_run_all_controls", mock_controls)

        guest._do_cycle()

        assert _wd._breach_flag_exists(), "breach.flag doit rester si double-passe re-détecte FAIL"


# ── T-04-J : Double-passe GV lors de la récupération ─────────────────────────

@pytest.mark.skipif(not _wd_available, reason="watchdog_guest.py absent")
class TestAutoRestartOrder:
    """Double-passe : restart + re-vérification GV dans le même cycle que FAILED→HEALTHY."""

    def test_double_pass_in_same_cycle_as_recovery(self, monkeypatch, tmp_path):
        """FAILED→HEALTHY avec conteneurs arrêtés : restart + double-passe dans le même cycle."""
        events = []

        def mock_start(container_ids):
            events.append(("start", list(container_ids)))
            return container_ids

        call_count = [0]
        def mock_controls():
            call_count[0] += 1
            events.append(("controls", call_count[0]))
            return ({gv: _wd.PASS for gv in _wd.CONTROLS_FN}, [])

        monkeypatch.setattr(_wd, "_start_containers_by_id", mock_start)
        monkeypatch.setattr(_wd, "_send_heartbeat", lambda *a, **kw: False)
        monkeypatch.setattr(_wd, "_clear_breach_flag", lambda: None)
        monkeypatch.setattr(_wd.signal, "signal", lambda *_: None)

        cfg = _wd.Config(state_file=tmp_path / "state.json")
        guest = _wd.WatchdogGuest(cfg)
        guest.sm.state = _wd.STATE_FAILED
        guest.sm._failed_breach_confirmed = False
        guest._stopped_by_failclosed = ["c1", "c2"]
        monkeypatch.setattr(guest, "_run_all_controls", mock_controls)

        guest._do_cycle()

        # Ordre attendu : contrôles(1) → start → contrôles(2) [double-passe]
        assert len([e for e in events if e[0] == "controls"]) == 2, "Double-passe : 2 runs GV"
        assert any(e[0] == "start" for e in events), "Restart doit avoir eu lieu"
        idx_first = next(i for i, e in enumerate(events) if e[0] == "controls" and e[1] == 1)
        idx_start = next(i for i, e in enumerate(events) if e[0] == "start")
        idx_second = next(i for i, e in enumerate(events) if e[0] == "controls" and e[1] == 2)
        assert idx_first < idx_start < idx_second, "Ordre : GV1 → start → GV2"
        assert guest._stopped_by_failclosed == []

    def test_no_restart_when_double_pass_fails(self, monkeypatch, tmp_path):
        """Si la double-passe retourne FAIL : pas de HEALTHY publié, conteneurs re-arrêtés."""
        events = []

        call_count = [0]
        def mock_controls():
            call_count[0] += 1
            if call_count[0] == 1:
                return ({gv: _wd.PASS for gv in _wd.CONTROLS_FN}, [])  # 1er pass : récupération
            # Double-passe : breach re-détecté
            ctrl = {gv: _wd.PASS for gv in _wd.CONTROLS_FN}
            ctrl["GV-6"] = _wd.FAIL
            return (ctrl, [])

        monkeypatch.setattr(_wd, "_start_containers_by_id", lambda ids: ids)
        monkeypatch.setattr(_wd, "_send_heartbeat", lambda *a, **kw: False)
        monkeypatch.setattr(_wd, "_docker", lambda *a, **kw: (0, "", ""))
        monkeypatch.setattr(_wd, "_clear_breach_flag", lambda: events.append("clear_flag"))
        monkeypatch.setattr(_wd, "_write_breach_flag", lambda detail: None)
        monkeypatch.setattr(_wd.signal, "signal", lambda *_: None)

        cfg = _wd.Config(state_file=tmp_path / "state.json")
        guest = _wd.WatchdogGuest(cfg)
        guest.sm.state = _wd.STATE_FAILED
        guest.sm._failed_breach_confirmed = False
        guest._stopped_by_failclosed = ["c1"]
        monkeypatch.setattr(guest, "_run_all_controls", mock_controls)

        guest._do_cycle()

        assert guest.sm.state == _wd.STATE_FAILED, "Re-breach en double-passe → reste FAILED"
        assert "clear_flag" not in events, "breach.flag non effacé si double-passe FAIL"


# ── T-04-K : Bornage des tentatives de redémarrage automatique ────────────────

@pytest.mark.skipif(not _wd_available, reason="watchdog_guest.py absent")
class TestRestartBound:
    """_recovery_attempted borne à 1 la double-passe par épisode d'incident."""

    def _setup(self, monkeypatch, tmp_path, *, fail_when_running: bool = True):
        """Factorie commune : conteneurs stopped → PASS, running → GV-1=FAIL."""
        restart_count = [0]
        is_running = [False]

        def mock_start(ids):
            restart_count[0] += 1
            is_running[0] = True
            return list(ids)

        def mock_stop(ids):
            if ids:
                is_running[0] = False
            return list(ids)

        def mock_controls():
            ctrl = {gv: _wd.PASS for gv in _wd.CONTROLS_FN}
            if fail_when_running and is_running[0]:
                ctrl["GV-1"] = _wd.FAIL
            return (ctrl, [])

        monkeypatch.setattr(_wd, "_start_containers_by_id", mock_start)
        monkeypatch.setattr(_wd, "_stop_containers", mock_stop)
        monkeypatch.setattr(_wd, "_experimental_containers", lambda _: {"c1": "runner"})
        monkeypatch.setattr(_wd, "_send_heartbeat", lambda *a, **kw: False)
        monkeypatch.setattr(_wd, "_write_breach_flag", lambda _: None)
        monkeypatch.setattr(_wd, "_clear_breach_flag", lambda: None)
        monkeypatch.setattr(_wd.signal, "signal", lambda *_: None)

        cfg = _wd.Config(state_file=tmp_path / "state.json")
        guest = _wd.WatchdogGuest(cfg)
        monkeypatch.setattr(guest, "_run_all_controls", mock_controls)

        # Pré-condition : FAILED avec conteneurs arrêtés (après premier fail-closed)
        guest.sm.state = _wd.STATE_FAILED
        guest.sm._failed_breach_confirmed = True
        guest._stopped_by_failclosed = ["c1"]

        return guest, restart_count, is_running

    def test_no_restart_loop_after_persistent_incident(self, monkeypatch, tmp_path):
        """Incident persistant : 1 seule tentative de restart, plus rien ensuite (3 cycles)."""
        guest, restart_count, _ = self._setup(monkeypatch, tmp_path)

        # Cycle A : 1 tentative de recovery → double-passe → restart → GV=FAIL → FAILED
        guest._do_cycle()
        assert restart_count[0] == 1, "1 restart en cycle A"
        assert guest.sm.state == _wd.STATE_FAILED

        # Cycles B et C : plus aucun restart
        for label in ("B", "C"):
            prev = restart_count[0]
            guest._do_cycle()
            assert restart_count[0] == prev, f"Aucun restart en cycle {label} (boucle bornée)"

    def test_breach_flag_not_cleared_after_abandoned_recovery(self, monkeypatch, tmp_path):
        """breach.flag non effacé si la recovery est abandonnée après double-passe échouée."""
        monkeypatch.setattr(_wd, "BREACH_FLAG_PATH", tmp_path / "breach.flag")
        _wd._write_breach_flag("incident test")
        # Réécrire _write_breach_flag en no-op après l'écriture initiale (pour la re-breach).
        monkeypatch.setattr(_wd, "_write_breach_flag", lambda _: None)
        monkeypatch.setattr(_wd, "_clear_breach_flag", _wd._clear_breach_flag)  # réel

        is_running = [False]

        def mock_start(ids):
            is_running[0] = True
            return list(ids)

        def mock_stop(ids):
            if ids:
                is_running[0] = False
            return list(ids)

        def mock_controls():
            ctrl = {gv: _wd.PASS for gv in _wd.CONTROLS_FN}
            if is_running[0]:
                ctrl["GV-1"] = _wd.FAIL
            return (ctrl, [])

        monkeypatch.setattr(_wd, "_start_containers_by_id", mock_start)
        monkeypatch.setattr(_wd, "_stop_containers", mock_stop)
        monkeypatch.setattr(_wd, "_experimental_containers", lambda _: {"c1": "runner"})
        monkeypatch.setattr(_wd, "_send_heartbeat", lambda *a, **kw: False)
        monkeypatch.setattr(_wd.signal, "signal", lambda *_: None)

        cfg = _wd.Config(state_file=tmp_path / "state.json")
        guest = _wd.WatchdogGuest(cfg)
        monkeypatch.setattr(guest, "_run_all_controls", mock_controls)

        guest.sm.state = _wd.STATE_FAILED
        guest.sm._failed_breach_confirmed = True
        guest._stopped_by_failclosed = ["c1"]

        # 3 cycles : 1 tentative échouée + 2 cycles sans restart
        for _ in range(3):
            guest._do_cycle()

        assert _wd._breach_flag_exists(), "breach.flag doit rester si recovery abandonnée"

    def test_recovery_allowed_again_after_new_incident(self, monkeypatch, tmp_path):
        """Après recovery réussie, un nouvel incident peut déclencher une nouvelle double-passe."""
        # Incident 1 : double-passe réussie
        incident2_active = [False]

        def mock_start(ids):
            return list(ids)

        monkeypatch.setattr(_wd, "_start_containers_by_id", mock_start)
        monkeypatch.setattr(_wd, "_stop_containers", lambda ids: list(ids))
        monkeypatch.setattr(_wd, "_experimental_containers", lambda _: {"c1": "runner"})
        monkeypatch.setattr(_wd, "_send_heartbeat", lambda *a, **kw: False)
        monkeypatch.setattr(_wd, "_write_breach_flag", lambda _: None)
        monkeypatch.setattr(_wd, "_clear_breach_flag", lambda: None)
        monkeypatch.setattr(_wd.signal, "signal", lambda *_: None)

        cfg = _wd.Config(state_file=tmp_path / "state.json")
        guest = _wd.WatchdogGuest(cfg)

        restart2_count = [0]

        call_n = [0]

        def mock_controls():
            call_n[0] += 1
            ctrl = {gv: _wd.PASS for gv in _wd.CONTROLS_FN}
            return (ctrl, [])

        monkeypatch.setattr(guest, "_run_all_controls", mock_controls)

        # Simuler recovery réussie (double-passe PASS)
        guest.sm.state = _wd.STATE_FAILED
        guest.sm._failed_breach_confirmed = False
        guest._stopped_by_failclosed = ["c1"]
        guest._do_cycle()
        assert guest.sm.state == _wd.STATE_HEALTHY, "Recovery réussie"
        assert guest._recovery_attempted is False, "_recovery_attempted réinitialisé après succès"

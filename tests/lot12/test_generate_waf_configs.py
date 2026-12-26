"""
tests/lot12/test_generate_waf_configs.py — Tests TDD LOT-12 : script de génération configs WAF.

Périmètre :
- Validation passe sur un entry valide
- Validation échoue sur id avec espace
- Validation échoue sur waf_vhost avec '$'
- Validation échoue sur waf_backend_url sans scheme
- Les fichiers générés ne contiennent aucun métacaractère dans les valeurs
- La target 'default' génère un fichier commentaire, pas un server block
- La target avec tls_backend=false ne génère pas de directives proxy_ssl_*
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

import importlib.util

_SCRIPT_PATH = Path(__file__).parent.parent.parent / "scripts" / "generate-waf-configs.py"
_spec = importlib.util.spec_from_file_location("generate_waf_configs", _SCRIPT_PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)

validate_entry = _mod.validate_entry
generate_configs = _mod.generate_configs


# ── Tests validate_entry ───────────────────────────────────────────────────────

class TestValidateEntry:
    def _valid_entry(self, **overrides) -> dict:
        base = {
            "id": "juice-shop",
            "name": "OWASP Juice Shop",
            "waf_vhost": "juice-shop",
            "waf_backend_url": "http://juice-shop-protected:3000",
            "baseline_url": "http://juice-shop-baseline:3000",
            "tls_backend": False,
            "image": "bkimminich/juice-shop",
            "version": "v17.1.1",
            "enabled": True,
        }
        base.update(overrides)
        return base

    def test_valid_entry_passes(self):
        """Un entry valide doit passer la validation sans exception."""
        entry = validate_entry(self._valid_entry())
        assert entry["id"] == "juice-shop"
        assert entry["waf_vhost"] == "juice-shop"

    def test_reject_id_with_space(self):
        """id avec espace → ValueError."""
        with pytest.raises(ValueError, match="id invalide"):
            validate_entry(self._valid_entry(id="invalid id"))

    def test_reject_id_with_uppercase(self):
        """id avec majuscule → ValueError."""
        with pytest.raises(ValueError, match="id invalide"):
            validate_entry(self._valid_entry(id="Juice-Shop"))

    def test_reject_waf_vhost_with_dollar(self):
        """waf_vhost avec '$' → ValueError (métacaractère shell)."""
        with pytest.raises(ValueError, match="caractère interdit|waf_vhost invalide"):
            validate_entry(self._valid_entry(waf_vhost="juice$shop"))

    def test_reject_waf_backend_url_without_scheme(self):
        """waf_backend_url sans schéma → ValueError."""
        with pytest.raises(ValueError, match="http://|https://"):
            validate_entry(self._valid_entry(waf_backend_url="juice-shop-protected:3000"))

    def test_reject_baseline_url_without_scheme(self):
        """baseline_url sans schéma → ValueError."""
        with pytest.raises(ValueError, match="http://|https://"):
            validate_entry(self._valid_entry(baseline_url="juice-shop-baseline:3000"))

    def test_reject_shell_meta_in_id(self):
        """id avec ';' → ValueError."""
        with pytest.raises(ValueError, match="caractère interdit|id invalide"):
            validate_entry(self._valid_entry(id="juice;shop"))

    def test_reject_shell_meta_in_baseline_url(self):
        """baseline_url avec '`' → ValueError."""
        with pytest.raises(ValueError, match="caractère interdit"):
            validate_entry(self._valid_entry(baseline_url="http://juice`shop-baseline:3000"))


# ── Tests generate_configs ────────────────────────────────────────────────────

def _make_targets_yml(tmp_path: Path, content: str) -> Path:
    p = tmp_path / "targets.yml"
    p.write_text(content, encoding="utf-8")
    return p


def _make_templates(tmp_path: Path) -> tuple[Path, Path]:
    """Crée des templates minimaux pour les tests."""
    modsec = tmp_path / "vhost-template-modsec.conf"
    coraza = tmp_path / "vhost-template-coraza.conf"
    modsec.write_text(
        "# Target: {id}\nserver {{ listen 443 ssl; server_name {waf_vhost};\n"
        "location / {{ proxy_pass {waf_backend_url};\n{tls_proxy_directives} }} }}",
        encoding="utf-8",
    )
    coraza.write_text(
        "# Target: {id}\nserver {{ listen 443 ssl; server_name {waf_vhost};\n"
        "location / {{ coraza on; proxy_pass {waf_backend_url};\n{tls_proxy_directives} }} }}",
        encoding="utf-8",
    )
    return modsec, coraza


_TARGETS_YAML = """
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
"""


class TestGenerateConfigs:
    def test_generates_files_for_enabled_non_default_targets(self, tmp_path):
        """Génère vhost-{id}-modsec.conf et vhost-{id}-coraza.conf pour juice-shop."""
        targets = _make_targets_yml(tmp_path, _TARGETS_YAML)
        out = tmp_path / "vhosts"
        modsec_tpl, coraza_tpl = _make_templates(tmp_path)

        generate_configs(targets, out, modsec_tpl, coraza_tpl)

        assert (out / "vhost-juice-shop-modsec.conf").exists()
        assert (out / "vhost-juice-shop-coraza.conf").exists()

    def test_default_target_generates_comment_file(self, tmp_path):
        """La target 'default' génère un fichier commentaire sans server block."""
        targets = _make_targets_yml(tmp_path, _TARGETS_YAML)
        out = tmp_path / "vhosts"
        modsec_tpl, coraza_tpl = _make_templates(tmp_path)

        generate_configs(targets, out, modsec_tpl, coraza_tpl)

        default_modsec = (out / "vhost-default-modsec.conf").read_text(encoding="utf-8")
        # Doit être un commentaire, pas un server block avec proxy_pass
        assert "server {" not in default_modsec
        assert "proxy_pass" not in default_modsec
        assert "GENERATED" in default_modsec or "#" in default_modsec

    def test_tls_backend_false_no_proxy_ssl_directives(self, tmp_path):
        """tls_backend=false → pas de directives proxy_ssl_* dans le fichier généré."""
        targets = _make_targets_yml(tmp_path, _TARGETS_YAML)
        out = tmp_path / "vhosts"
        modsec_tpl, coraza_tpl = _make_templates(tmp_path)

        generate_configs(targets, out, modsec_tpl, coraza_tpl)

        juice_modsec = (out / "vhost-juice-shop-modsec.conf").read_text(encoding="utf-8")
        assert "proxy_ssl_trusted_certificate" not in juice_modsec

    def test_no_shell_metacharacters_in_substituted_values(self, tmp_path):
        """Les valeurs du catalogue substituées (id, vhost, URLs) ne contiennent pas de métacaractères.

        On vérifie que les valeurs réelles (pas la syntaxe nginx) sont propres.
        La syntaxe nginx utilise légitimement ';' — ce n'est pas un métacaractère dans ce contexte.
        On teste donc la validation à la source (validate_entry), pas le fichier final.
        """
        import re
        # Ces entrées passent validate_entry : leurs valeurs sont propres
        clean_entries = [
            {
                "id": "juice-shop",
                "name": "OWASP Juice Shop",
                "waf_vhost": "juice-shop",
                "waf_backend_url": "http://juice-shop-protected:3000",
                "baseline_url": "http://juice-shop-baseline:3000",
                "tls_backend": False,
                "enabled": True,
            }
        ]
        shell_meta = re.compile(r'[`$;|&<>()\n\\]')
        for entry_raw in clean_entries:
            validated = validate_entry(entry_raw)
            # Vérifier que les valeurs du catalogue ne contiennent pas de métacaractères
            for field in ("id", "waf_vhost", "waf_backend_url", "baseline_url"):
                v = validated[field]
                assert not shell_meta.search(v), (
                    f"Métacaractère shell dans la valeur {field}={v!r}"
                )

    def test_waf_vhost_substituted_in_server_name(self, tmp_path):
        """Le waf_vhost est correctement substitué dans le fichier généré."""
        targets = _make_targets_yml(tmp_path, _TARGETS_YAML)
        out = tmp_path / "vhosts"
        modsec_tpl, coraza_tpl = _make_templates(tmp_path)

        generate_configs(targets, out, modsec_tpl, coraza_tpl)

        content = (out / "vhost-juice-shop-modsec.conf").read_text(encoding="utf-8")
        assert "juice-shop" in content
        # Vérifier qu'il n'y a pas de placeholder non substitué
        assert "{waf_vhost}" not in content
        assert "{waf_backend_url}" not in content
        assert "{id}" not in content

    def test_stale_vhost_deleted_on_disable(self, tmp_path):
        """Désactiver une cible supprime ses fichiers vhosts existants (pas de config résiduelle)."""
        out = tmp_path / "vhosts"
        modsec_tpl, coraza_tpl = _make_templates(tmp_path)

        # 1re génération : juice-shop activé → fichiers créés
        targets_enabled = _make_targets_yml(tmp_path, _TARGETS_YAML)
        generate_configs(targets_enabled, out, modsec_tpl, coraza_tpl)
        assert (out / "vhost-juice-shop-modsec.conf").exists()
        assert (out / "vhost-juice-shop-coraza.conf").exists()

        # Désactivation de juice-shop
        disabled_yaml = _TARGETS_YAML.replace("enabled: true\n", "enabled: false\n", 1)
        # Seul juice-shop est désactivé (default reste activé)
        targets_disabled = _make_targets_yml(tmp_path, _TARGETS_YAML.replace(
            "  - id: juice-shop\n"
            "    name: \"OWASP Juice Shop\"\n"
            "    waf_vhost: \"juice-shop\"\n"
            "    waf_backend_url: \"http://juice-shop-protected:3000\"\n"
            "    baseline_url: \"http://juice-shop-baseline:3000\"\n"
            "    tls_backend: false\n"
            "    image: \"bkimminich/juice-shop\"\n"
            "    version: \"v17.1.1\"\n"
            "    enabled: true\n",
            "  - id: juice-shop\n"
            "    name: \"OWASP Juice Shop\"\n"
            "    waf_vhost: \"juice-shop\"\n"
            "    waf_backend_url: \"http://juice-shop-protected:3000\"\n"
            "    baseline_url: \"http://juice-shop-baseline:3000\"\n"
            "    tls_backend: false\n"
            "    image: \"bkimminich/juice-shop\"\n"
            "    version: \"v17.1.1\"\n"
            "    enabled: false\n",
        ))
        generate_configs(targets_disabled, out, modsec_tpl, coraza_tpl)

        # Les fichiers obsolètes doivent avoir été supprimés
        assert not (out / "vhost-juice-shop-modsec.conf").exists(), (
            "vhost-juice-shop-modsec.conf doit être supprimé quand juice-shop est désactivé"
        )
        assert not (out / "vhost-juice-shop-coraza.conf").exists(), (
            "vhost-juice-shop-coraza.conf doit être supprimé quand juice-shop est désactivé"
        )
        # default reste intact
        assert (out / "vhost-default-modsec.conf").exists()

    def test_idempotent_generation(self, tmp_path):
        """Exécuter generate_configs deux fois produit exactement le même résultat."""
        targets = _make_targets_yml(tmp_path, _TARGETS_YAML)
        out = tmp_path / "vhosts"
        modsec_tpl, coraza_tpl = _make_templates(tmp_path)

        generate_configs(targets, out, modsec_tpl, coraza_tpl)
        files_after_first = {f.name: f.read_text() for f in sorted(out.glob("*.conf"))}

        generate_configs(targets, out, modsec_tpl, coraza_tpl)
        files_after_second = {f.name: f.read_text() for f in sorted(out.glob("*.conf"))}

        assert files_after_first == files_after_second, (
            "La génération doit être idempotente : le résultat est identique au 2e appel"
        )

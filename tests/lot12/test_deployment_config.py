"""
tests/lot12/test_deployment_config.py — Tests de cohérence des fichiers de déploiement LOT-12.

Ces tests vérifient les propriétés structurelles qui n'ont pas été détectées lors de la
qualification T-12-E :
- waf/conf.d/lot12-vhosts-modsec.conf contient la directive include vhosts (F45 ModSec)
- docker-compose.lot-12.yml monte ce fichier conf.d dans le WAF (F45 ModSec)
- docker-compose.lot-12.yml monte le répertoire vhosts pour waf (F45)
- docker-compose.lot-12.yml monte targets.yml pour le runner (F44)
- docker-compose.target-juice-shop.yml ne définit pas WAF_ALLOWED_BASELINES (F44)
- docker-compose.target-juice-shop.yml ne monte pas vhosts (montage dans lot-12.yml)
- Le répertoire waf/conf.d/vhosts existe sur l'hôte (prérequis montage bind)

Note architecture F45 ModSec : le template nginx ModSecurity est baked dans l'image et traité
par 20-envsubst-on-templates.sh au démarrage → /etc/nginx/nginx.conf (via nginx-modsec-writable.conf).
Pour injecter l'include vhosts sans rebuild image, un fichier stub est bind-monté dans conf.d/,
capturé automatiquement par include /etc/nginx/conf.d/*.conf; du template.

Périmètre : inspection de fichiers statiques. Aucun container démarré.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent


class TestModsecVhostsConfd:
    """F45 ModSec : waf/conf.d/lot12-vhosts-modsec.conf doit inclure les vhosts."""

    _CONF = ROOT / "waf" / "conf.d" / "lot12-vhosts-modsec.conf"

    def test_file_exists(self):
        """Le fichier stub conf.d doit exister (bind-monté dans le WAF via lot-12.yml)."""
        assert self._CONF.exists(), (
            f"{self._CONF} doit exister — il est bind-monté par docker-compose.lot-12.yml "
            "dans /etc/nginx/conf.d/ pour injecter l'include vhosts sans rebuild image (F45)"
        )

    def test_has_vhosts_include(self):
        """Doit contenir include .../conf.d/vhosts/*-modsec.conf pour charger les targets."""
        content = self._CONF.read_text(encoding="utf-8")
        assert re.search(r"include\s+[^\n]*conf\.d/vhosts/\*-modsec\.conf", content), (
            f"{self._CONF.name} doit contenir 'include .../conf.d/vhosts/*-modsec.conf' "
            "pour charger les vhosts targets supplémentaires (F45)"
        )

    def test_modsec_confd_mounted_in_lot12(self):
        """docker-compose.lot-12.yml doit monter lot12-vhosts-modsec.conf dans conf.d/."""
        compose = ROOT / "docker-compose.lot-12.yml"
        content = compose.read_text(encoding="utf-8")
        assert re.search(r"lot12-vhosts-modsec\.conf.*:/etc/nginx/conf\.d/lot12-vhosts-modsec\.conf", content), (
            "lot-12.yml doit monter ./waf/conf.d/lot12-vhosts-modsec.conf dans conf.d/ (F45 ModSec)"
        )


class TestLot12ComposeMounts:
    """F44 + F45 : docker-compose.lot-12.yml doit monter les ressources nécessaires."""

    _COMPOSE = ROOT / "docker-compose.lot-12.yml"

    def test_runner_service_mounts_targets_yml(self):
        """Le runner doit recevoir targets.yml pour dériver ALLOWED_BASELINE_URLS (F44)."""
        content = self._COMPOSE.read_text(encoding="utf-8")
        assert re.search(r"targets\.yml.*:/app/targets\.yml", content), (
            "lot-12.yml doit monter ./targets.yml:/app/targets.yml:ro pour le runner (F44)"
        )

    def test_waf_service_mounts_vhosts_dir(self):
        """Le WAF doit avoir le répertoire vhosts monté pour charger les targets (F45)."""
        content = self._COMPOSE.read_text(encoding="utf-8")
        assert re.search(r"waf/conf\.d/vhosts.*:/etc/nginx/conf\.d/vhosts", content), (
            "lot-12.yml doit monter ./waf/conf.d/vhosts pour le service waf (F45)"
        )

    def test_vhosts_dir_exists_on_host(self):
        """Le répertoire vhosts doit exister sur l'hôte (prérequis du bind mount)."""
        vhosts_dir = ROOT / "waf" / "conf.d" / "vhosts"
        assert vhosts_dir.is_dir(), (
            f"{vhosts_dir} doit exister sur l'hôte pour que le bind mount fonctionne"
        )


class TestNginxCorazaConf:
    """F45 Coraza : nginx-coraza.conf doit inclure les vhosts (cohérence avec ModSecurity)."""

    _CONF = ROOT / "waf" / "nginx-coraza.conf"

    def test_has_vhosts_include(self):
        """Doit contenir include .../conf.d/vhosts/*-coraza.conf."""
        content = self._CONF.read_text(encoding="utf-8")
        assert re.search(r"include\s+[^\n]*conf\.d/vhosts/\*-coraza\.conf", content), (
            f"{self._CONF.name} doit contenir 'include .../conf.d/vhosts/*-coraza.conf' (F45)"
        )


class TestTargetJuiceShopCompose:
    """F44 : target-juice-shop.yml ne doit pas définir WAF_ALLOWED_BASELINES ni monter vhosts."""

    _COMPOSE = ROOT / "docker-compose.target-juice-shop.yml"

    def test_no_waf_allowed_baselines(self):
        """WAF_ALLOWED_BASELINES écrase les targets précédentes — ne doit pas être défini ici."""
        content = self._COMPOSE.read_text(encoding="utf-8")
        assert "WAF_ALLOWED_BASELINES" not in content, (
            "target-juice-shop.yml ne doit pas définir WAF_ALLOWED_BASELINES : "
            "les baselines sont dérivées depuis targets.yml par _load_baseline_urls() (F44)"
        )

    def test_vhosts_not_mounted_here(self):
        """Le montage vhosts est délégué à lot-12.yml pour éviter la duplication."""
        content = self._COMPOSE.read_text(encoding="utf-8")
        assert "conf.d/vhosts" not in content, (
            "Le montage du répertoire vhosts doit être dans lot-12.yml, "
            "pas dans target-juice-shop.yml (duplication évitée en F45)"
        )

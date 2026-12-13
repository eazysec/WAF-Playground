"""
tests/lot04/test_compose_lot04.py — Tests statiques T-04-A : analyse du fichier
docker-compose.lot-04.yml sans exécuter de conteneur.

Périmètre :
- Topologie réseau : memberships conformes à NETWORK-TOPOLOGY-V1.md (LOT-04).
- Ports : port :443 publié uniquement sur frontend-nginx, aucun autre port publié hôte.
- Pas de wildcard 0.0.0.0 ni bind ::* (sauf publication explicite restreinte à 192.168.56.101).
- Réseaux internes : waf-lab-management/ingress/backend/baseline/observation tous internal: true.
- waf-lab-public : internal: false (justifié — publication port :443, frontend-nginx uniquement).
- Variables d'environnement critiques présentes (WAF_TARGET_PORT, WAF_ADAPTER, etc.).
- Labels waf-playground.lot: "04" sur tous les services.

Ces tests sont GREEN dès que docker-compose.lot-04.yml est correctement écrit (T-04-A).
Les tests comportementaux (services qui démarrent, isolation réseau) sont en T-04-M.
"""
import pathlib
import pytest
import yaml

COMPOSE_FILE = pathlib.Path(__file__).parents[2] / "docker-compose.lot-04.yml"


@pytest.fixture(scope="module")
def compose() -> dict:
    """Charge le fichier compose en mémoire une fois par module."""
    with COMPOSE_FILE.open() as f:
        return yaml.safe_load(f)


# ── Topologie réseau attendue ──────────────────────────────────────────────
# Source : NETWORK-TOPOLOGY-V1.md, tableau "Services membres LOT-04"

EXPECTED_NETWORKS = {
    "frontend-nginx": {"waf-lab-public", "waf-lab-management"},
    "backend": {"waf-lab-management"},
    "runner": {"waf-lab-management", "waf-lab-ingress", "waf-lab-baseline"},
    "waf": {"waf-lab-ingress", "waf-lab-backend", "waf-lab-observation"},
    "target": {"waf-lab-backend", "waf-lab-observation"},
    "target-baseline": {"waf-lab-baseline"},
    "collecteur": {"waf-lab-observation"},
}

# Réseaux qui doivent être internal: true
INTERNAL_NETWORKS = {
    "waf-lab-management",
    "waf-lab-ingress",
    "waf-lab-backend",
    "waf-lab-baseline",
    "waf-lab-observation",
}

# Seul réseau autorisé à ne PAS être internal
PUBLIC_NETWORK = "waf-lab-public"


class TestComposeNetworks:
    """Vérifie la topologie réseau du compose LOT-04."""

    def test_all_expected_services_present(self, compose):
        services = set(compose.get("services", {}).keys())
        assert services == set(EXPECTED_NETWORKS.keys()), (
            f"Services attendus : {set(EXPECTED_NETWORKS.keys())} — trouvés : {services}"
        )

    def test_all_expected_networks_defined(self, compose):
        networks = set(compose.get("networks", {}).keys())
        all_expected = INTERNAL_NETWORKS | {PUBLIC_NETWORK}
        assert all_expected.issubset(networks), (
            f"Réseaux manquants : {all_expected - networks}"
        )

    @pytest.mark.parametrize("service,expected_nets", EXPECTED_NETWORKS.items())
    def test_service_network_membership(self, compose, service, expected_nets):
        """Chaque service est membre exactement des bons réseaux."""
        srv = compose["services"][service]
        actual = set(srv.get("networks", []))
        assert actual == expected_nets, (
            f"{service} : réseaux attendus={expected_nets}, trouvés={actual}"
        )

    @pytest.mark.parametrize("net", sorted(INTERNAL_NETWORKS))
    def test_internal_networks_are_internal_true(self, compose, net):
        """Les 5 réseaux fonctionnels doivent être internal: true."""
        net_def = compose["networks"][net]
        assert net_def.get("internal") is True, (
            f"{net} doit être internal: true"
        )

    def test_public_network_is_not_internal(self, compose):
        """waf-lab-public n'est pas internal (requis pour DNAT port :443)."""
        net_def = compose["networks"][PUBLIC_NETWORK]
        # internal absent ou False
        assert not net_def.get("internal", False), (
            f"{PUBLIC_NETWORK} ne doit pas être internal: true"
        )

    def test_no_service_other_than_frontend_on_public_network(self, compose):
        """Seul frontend-nginx est autorisé sur waf-lab-public."""
        for svc, cfg in compose["services"].items():
            nets = set(cfg.get("networks", []))
            if svc != "frontend-nginx":
                assert PUBLIC_NETWORK not in nets, (
                    f"{svc} ne doit pas être sur {PUBLIC_NETWORK}"
                )


class TestComposePorts:
    """Vérifie les publications de port."""

    def test_only_frontend_nginx_publishes_port(self, compose):
        """Un seul service publie un port vers l'hôte : frontend-nginx."""
        for svc, cfg in compose["services"].items():
            ports = cfg.get("ports", [])
            if svc == "frontend-nginx":
                assert len(ports) > 0, "frontend-nginx doit publier au moins un port"
            else:
                assert len(ports) == 0, (
                    f"{svc} ne doit publier aucun port hôte (trouvé : {ports})"
                )

    def test_frontend_nginx_publishes_443_on_host_only_ip(self, compose):
        """frontend-nginx publie le port :443 sur 192.168.56.101 uniquement."""
        ports = compose["services"]["frontend-nginx"]["ports"]
        port_strings = [str(p) for p in ports]
        assert any("443" in p and "192.168.56.101" in p for p in port_strings), (
            f"Port 443 sur 192.168.56.101 attendu dans {port_strings}"
        )

    def test_no_wildcard_port_binding(self, compose):
        """Aucun port ne doit binder sur 0.0.0.0 (wildcard IPv4)."""
        for svc, cfg in compose["services"].items():
            for port in cfg.get("ports", []):
                port_str = str(port)
                assert not port_str.startswith("0.0.0.0:"), (
                    f"{svc} : liaison wildcard 0.0.0.0 interdite ({port_str})"
                )


class TestComposeEnvironment:
    """Vérifie la présence des variables d'environnement critiques."""

    def test_waf_target_port_set_on_waf(self, compose):
        env = compose["services"]["waf"].get("environment", {})
        assert "WAF_TARGET_PORT" in env, "WAF_TARGET_PORT manquant sur waf"
        assert env["WAF_TARGET_PORT"] == "8001", (
            f"WAF_TARGET_PORT doit valoir '8001', trouvé : {env['WAF_TARGET_PORT']}"
        )

    def test_waf_target_port_set_on_target(self, compose):
        env = compose["services"]["target"].get("environment", {})
        assert "WAF_TARGET_PORT" in env, "WAF_TARGET_PORT manquant sur target"

    def test_waf_target_port_set_on_target_baseline(self, compose):
        env = compose["services"]["target-baseline"].get("environment", {})
        assert "WAF_TARGET_PORT" in env, "WAF_TARGET_PORT manquant sur target-baseline"

    def test_waf_target_port_set_on_runner(self, compose):
        env = compose["services"]["runner"].get("environment", {})
        assert "WAF_TARGET_PORT" in env, "WAF_TARGET_PORT manquant sur runner"

    def test_waf_adapter_set_on_waf(self, compose):
        env = compose["services"]["waf"].get("environment", {})
        assert "WAF_ADAPTER" in env, "WAF_ADAPTER manquant sur waf"

    def test_target_baseline_has_no_backend_url(self, compose):
        """target-baseline n'est pas sur waf-lab-management : pas de WAF_BACKEND_URL."""
        env = compose["services"]["target-baseline"].get("environment", {})
        assert "WAF_BACKEND_URL" not in env, (
            "target-baseline ne doit pas avoir WAF_BACKEND_URL (non membre de management)"
        )

    def test_target_baseline_has_no_collector_url(self, compose):
        """target-baseline n'envoie pas directement vers collecteur (runner collecte)."""
        env = compose["services"]["target-baseline"].get("environment", {})
        assert "WAF_COLLECTOR_URL" not in env, (
            "target-baseline ne doit pas avoir WAF_COLLECTOR_URL (runner collecte directement)"
        )

    def test_vulnerable_mode_not_authorized_in_compose(self, compose):
        """WAF_TARGET_VULNERABLE_AUTHORIZED ne doit pas être décommenté dans les env."""
        for svc, cfg in compose["services"].items():
            env = cfg.get("environment", {})
            assert "WAF_TARGET_VULNERABLE_AUTHORIZED" not in env, (
                f"{svc} : WAF_TARGET_VULNERABLE_AUTHORIZED ne doit pas être actif en LOT-04"
            )


class TestComposeLabels:
    """Vérifie la présence des labels sur tous les services."""

    @pytest.mark.parametrize("service", EXPECTED_NETWORKS.keys())
    def test_service_has_lot04_label(self, compose, service):
        labels = compose["services"][service].get("labels", {})
        assert labels.get("waf-playground.lot") == "04", (
            f"{service} : label waf-playground.lot='04' manquant"
        )

    @pytest.mark.parametrize("service", EXPECTED_NETWORKS.keys())
    def test_service_has_service_label(self, compose, service):
        labels = compose["services"][service].get("labels", {})
        assert "waf-playground.service" in labels, (
            f"{service} : label waf-playground.service manquant"
        )
        assert labels["waf-playground.service"] == service, (
            f"{service} : label waf-playground.service doit valoir '{service}', "
            f"trouvé : {labels['waf-playground.service']}"
        )


class TestComposeVolumes:
    """Vérifie les volumes partagés critiques."""

    def test_tls_volume_mounted_ro_on_consumer_services(self, compose):
        """Les services consommateurs de TLS montent waf-tls-lot04 en lecture seule."""
        # target-baseline inclus : runner valide son cert serveur via CA (session TLS runner→baseline).
        tls_consumers = [
            "frontend-nginx", "runner", "waf", "target", "target-baseline", "collecteur",
        ]
        for svc in tls_consumers:
            volumes = compose["services"][svc].get("volumes", [])
            tls_vols = [v for v in volumes if "waf-tls-lot04" in str(v)]
            assert tls_vols, f"{svc} doit monter waf-tls-lot04"
            assert any(":ro" in str(v) for v in tls_vols), (
                f"{svc} doit monter waf-tls-lot04 en lecture seule (:ro)"
            )

    def test_observations_volume_mounted_on_collecteur(self, compose):
        """collecteur monte le volume d'observations."""
        volumes = compose["services"]["collecteur"].get("volumes", [])
        assert any("waf-observations-lot04" in str(v) for v in volumes), (
            "collecteur doit monter waf-observations-lot04"
        )

    def test_target_baseline_has_no_mtls_client_cert(self, compose):
        """target-baseline n'envoie pas au collecteur : pas de cert client mTLS."""
        env = compose["services"]["target-baseline"].get("environment", {})
        assert "WAF_COLLECTOR_CERT" not in env, (
            "target-baseline ne doit pas avoir WAF_COLLECTOR_CERT "
            "(runner collecte directement, pas de canal observation pour baseline)"
        )

    def test_target_baseline_has_tls_server_cert(self, compose):
        """target-baseline a un cert serveur TLS (runner → target-baseline valide via CA)."""
        env = compose["services"]["target-baseline"].get("environment", {})
        assert "WAF_TLS_CERT" in env, "target-baseline doit avoir WAF_TLS_CERT"
        assert "WAF_TLS_KEY" in env, "target-baseline doit avoir WAF_TLS_KEY"


class TestComposeHealthchecks:
    """Vérifie la présence des healthchecks sur tous les services."""

    @pytest.mark.parametrize("service", EXPECTED_NETWORKS.keys())
    def test_service_has_healthcheck(self, compose, service):
        cfg = compose["services"][service]
        assert "healthcheck" in cfg, f"{service} : healthcheck manquant"
        hc = cfg["healthcheck"]
        assert "test" in hc, f"{service} : healthcheck.test manquant"


class TestNonRegression:
    """Vérifie la non-régression avec LOT-03."""

    def test_lot04_networks_dont_conflict_with_lot03(self, compose):
        """Les noms de réseaux LOT-04 ne doivent pas correspondre aux noms LOT-03."""
        lot03_networks = {"waf-lab-public", "waf-lab-internal"}
        lot04_networks = set(compose.get("networks", {}).keys())
        # waf-lab-public apparaît dans les 2 — c'est intentionnel et documenté
        # Le seul conflit à éviter : waf-lab-internal (lot-03) ne doit pas apparaître
        assert "waf-lab-internal" not in lot04_networks, (
            "waf-lab-internal appartient à LOT-03 et ne doit pas être redéfini en LOT-04"
        )

    def test_lot04_volumes_dont_conflict_with_lot03(self, compose):
        """Les noms de volumes LOT-04 se distinguent des volumes LOT-03."""
        lot03_volumes = {"waf-backend-data", "waf-target-data"}
        lot04_volumes = set(compose.get("volumes", {}).keys())
        overlap = lot03_volumes & lot04_volumes
        assert not overlap, (
            f"Volumes partagés avec LOT-03 (risque de collision) : {overlap}"
        )

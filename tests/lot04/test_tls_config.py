"""
tests/lot04/test_tls_config.py — Tests TLS T-04-B : vérification du script de génération
et des certificats produits (analyse statique + validation de structure).

Phase RED → GREEN :
- RED : script absent ou certs non générés.
- GREEN : script présent, certs dans le bon répertoire avec les bons SANs.

Les tests de comportement TLS (connexion réelle, validation CA, refus cert invalide)
sont dans tests/lot04/test_tls_behavior.py (nécessitent des conteneurs — T-04-G scope).
"""
import os
import re
import sys
import pathlib
import stat
import subprocess
import pytest

VM_IP = os.environ.get('VM_IP', '')
if not VM_IP: sys.exit('VM_IP non défini — sourcer exploitation/config.env')
_oct = r'(25[0-5]|2[0-4]\d|1\d{2}|[1-9]\d|\d)'
if not re.match(fr'^{_oct}(\.{_oct}){{3}}$', VM_IP): sys.exit(f'VM_IP invalide : {VM_IP!r}')
if not VM_IP.startswith('192.168.56.'): sys.exit(f'VM_IP hors réseau host-only : {VM_IP!r}')

PROJECT = pathlib.Path(__file__).parents[2]
TLS_SCRIPT = PROJECT / "infra" / "scripts" / "tls" / "gen-ca-and-certs.sh"
# Répertoire de sortie local (ne pas versionner — .gitignore)
CERTS_DIR = PROJECT / "certs" / "lot04"

# Services et leurs certs attendus (relatifs à CERTS_DIR)
EXPECTED_CERTS = {
    "ca/ca.crt": "certificat CA public",
    "frontend/tls.crt": "cert serveur frontend-nginx",
    "frontend/tls.key": "clé privée frontend-nginx",
    "waf/server.crt": "cert serveur WAF (session runner→WAF)",
    "waf/server.key": "clé privée WAF serveur",
    "waf/client.crt": "cert client WAF (mTLS WAF→collecteur)",
    "waf/client.key": "clé privée WAF client",
    "target/server.crt": "cert serveur target (session WAF→target)",
    "target/server.key": "clé privée target serveur",
    "target/client.crt": "cert client target (mTLS target→collecteur)",
    "target/client.key": "clé privée target client",
    "target-baseline/server.crt": "cert serveur target-baseline (session runner→baseline)",
    "target-baseline/server.key": "clé privée target-baseline",
    "collecteur/server.crt": "cert serveur collecteur (mTLS)",
    "collecteur/server.key": "clé privée collecteur",
}

# La clé CA ne doit PAS se trouver dans le répertoire de sortie (reste sur l'hôte)
CA_KEY_MUST_NOT_BE_IN_CERTS = CERTS_DIR / "ca" / "ca.key"

# SANs attendus par service (noms DNS Docker)
EXPECTED_SANS = {
    "frontend/tls.crt": ["DNS:frontend-nginx", f"IP Address:{VM_IP}"],
    "waf/server.crt": ["DNS:waf"],
    "waf/client.crt": ["DNS:waf"],
    "target/server.crt": ["DNS:target"],
    "target/client.crt": ["DNS:target"],
    "target-baseline/server.crt": ["DNS:target-baseline"],
    "collecteur/server.crt": ["DNS:collecteur"],
}


class TestTLSScriptPresence:
    """Vérifie que le script de génération est présent et exécutable. Phase RED : script absent."""

    def test_tls_script_exists(self):
        assert TLS_SCRIPT.exists(), (
            f"Script de génération TLS absent : {TLS_SCRIPT}\n"
            "Créer infra/scripts/tls/gen-ca-and-certs.sh (T-04-B)."
        )

    def test_tls_script_is_executable(self):
        if not TLS_SCRIPT.exists():
            pytest.skip("Script absent")
        mode = TLS_SCRIPT.stat().st_mode
        assert mode & stat.S_IXUSR, f"{TLS_SCRIPT} doit être exécutable"

    def test_tls_script_has_no_private_key_in_volume_path(self):
        """Le script ne doit pas copier ca.key dans le répertoire de sortie (volume)."""
        if not TLS_SCRIPT.exists():
            pytest.skip("Script absent")
        content = TLS_SCRIPT.read_text()
        # ca.key ne doit pas apparaître dans un chemin de sortie (certs/lot04/ca/)
        assert "certs/lot04/ca/ca.key" not in content, (
            "Le script ne doit pas copier ca.key dans le répertoire de sortie (volume Docker)"
        )

    def test_gitignore_excludes_certs_directory(self):
        """certs/ doit être dans .gitignore (clés privées jamais versionnées)."""
        gitignore = PROJECT / ".gitignore"
        assert gitignore.exists(), ".gitignore manquant à la racine du projet"
        content = gitignore.read_text()
        assert "certs/" in content or "certs" in content, (
            ".gitignore doit exclure le répertoire certs/ (clés privées)"
        )


@pytest.mark.skipif(
    not CERTS_DIR.exists(),
    reason="Certs non générés (exécuter gen-ca-and-certs.sh d'abord — T-04-B)",
)
class TestGeneratedCertificates:
    """Vérifie la structure et le contenu des certificats générés. Skippé si absent."""

    def test_ca_key_not_in_certs_dir(self):
        """La clé CA privée ne doit pas se trouver dans le répertoire de sortie."""
        assert not CA_KEY_MUST_NOT_BE_IN_CERTS.exists(), (
            f"ca.key trouvé dans le répertoire de sortie {CERTS_DIR}/ca/ — "
            "il ne doit jamais être copié dans le volume Docker"
        )

    @pytest.mark.parametrize("cert_path,description", EXPECTED_CERTS.items())
    def test_expected_cert_file_exists(self, cert_path, description):
        path = CERTS_DIR / cert_path
        assert path.exists(), f"{description} manquant : {path}"
        assert path.stat().st_size > 0, f"{description} vide : {path}"

    @pytest.mark.parametrize("cert_path,sans", EXPECTED_SANS.items())
    def test_cert_has_correct_san(self, cert_path, sans):
        """Vérifie les SANs de chaque certificat via openssl."""
        cert_file = CERTS_DIR / cert_path
        if not cert_file.exists():
            pytest.skip(f"Cert absent : {cert_file}")
        result = subprocess.run(
            ["openssl", "x509", "-noout", "-text", "-in", str(cert_file)],
            capture_output=True, text=True,
        )
        assert result.returncode == 0, f"openssl a échoué sur {cert_file}: {result.stderr}"
        for san in sans:
            assert san in result.stdout, (
                f"{cert_path} : SAN '{san}' manquant. SANs trouvés :\n{result.stdout}"
            )

    @pytest.mark.parametrize("cert_path", [
        k for k in EXPECTED_CERTS if k.endswith(".crt") and k != "ca/ca.crt"
    ])
    def test_cert_signed_by_ca(self, cert_path):
        """Chaque certificat doit être signé par la CA locale (vérification de la chaîne)."""
        cert_file = CERTS_DIR / cert_path
        ca_cert = CERTS_DIR / "ca" / "ca.crt"
        if not cert_file.exists() or not ca_cert.exists():
            pytest.skip(f"Cert ou CA absent")
        result = subprocess.run(
            ["openssl", "verify", "-CAfile", str(ca_cert), str(cert_file)],
            capture_output=True, text=True,
        )
        assert result.returncode == 0, (
            f"{cert_path} non signé par la CA : {result.stdout}{result.stderr}"
        )

    def test_key_files_permissions_restrictive(self):
        """Les clés privées doivent être en 0o600 (accessible uniquement au propriétaire)."""
        for cert_path in EXPECTED_CERTS:
            if cert_path.endswith(".key"):
                key_file = CERTS_DIR / cert_path
                if not key_file.exists():
                    continue
                mode = key_file.stat().st_mode & 0o777
                assert mode == 0o600, (
                    f"{cert_path} : permissions {oct(mode)}, attendu 0o600"
                )

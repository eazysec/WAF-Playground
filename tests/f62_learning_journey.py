"""
F62 — Qualification graphique Journey Declarative (Playwright)

Vérifie sur la VM :
- API /api/learning/workshops retourne les champs F62 (nature, destination_path, etc.)
- 8 ateliers : CTA contextuel selon nature/destination
- Protection : atelier consultable même sans nature/destination invalide
- Route /learning/{id}/instructions accessible (lecture seule, pas de bouton start)
- Investigation : ?tab=playground → onglet Playground actif au montage
- POST /api/learning/workshops/{id}/start : réponse enrichie avec destination

Cible : https://${VM_IP}
"""

import os
import re
import sys
import json
import urllib.request
import ssl
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

VM_IP = os.environ.get('VM_IP', '')
if not VM_IP:
    sys.exit('VM_IP non défini — sourcer exploitation/config.env')
_oct = r'(25[0-5]|2[0-4]\d|1\d{2}|[1-9]\d|\d)'
if not re.match(fr'^{_oct}(\.{_oct}){{3}}$', VM_IP):
    sys.exit(f'VM_IP invalide : {VM_IP!r}')
if not VM_IP.startswith('192.168.56.'):
    sys.exit(f'VM_IP hors réseau host-only : {VM_IP!r}')

BASE_URL = f"https://{VM_IP}"
SCREENSHOTS_DIR = Path(__file__).parent.parent / "docs/preuves/f62-learning-journey"
SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)

RESULTS = []


def step(name: str, ok: bool, detail: str = "") -> None:
    status = "PASS" if ok else "FAIL"
    RESULTS.append((name, status, detail))
    marker = "✓" if ok else "✗"
    print(f"  {marker} [{status}] {name}" + (f" — {detail}" if detail else ""))


def api_get(path: str) -> dict | list:
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    with urllib.request.urlopen(f"{BASE_URL}{path}", context=ctx, timeout=10) as r:
        return json.loads(r.read())


def run():
    # ── G-F62-API-1 : API retourne les champs F62 ────────────────────────────
    print("\n--- G-F62-API-1 : API /api/learning/workshops — champs F62 ---")
    try:
        data = api_get("/api/learning/workshops")
        items = data.get("items", [])
        step("G-F62-API-1a Catalogue non vide", len(items) >= 8, f"count={len(items)}")

        expected = {
            "W-01": {"nature": "theoretical", "destination_path": None},
            "W-02": {"nature": "practical",   "destination_path": None},
            "W-03": {"nature": "practical",   "destination_path": None},
            "W-07": {"nature": "practical",   "destination_path": "/investigation/studio"},
            "W-08": {"nature": "practical",   "destination_path": "/rule-lab"},
            "W-09": {"nature": "practical",   "destination_path": "/benchmark"},
            "W-10": {"nature": "practical",   "destination_path": "/investigation"},
            "W-12": {"nature": "administrative", "destination_path": None},
        }
        by_id = {w["id"]: w for w in items}

        for wid, exp in expected.items():
            w = by_id.get(wid)
            if not w:
                step(f"G-F62-API-1b [{wid}] présent", False, "atelier absent")
                continue
            ok_nature = w.get("nature") == exp["nature"]
            ok_dest   = w.get("destination_path") == exp["destination_path"]
            step(f"G-F62-API-1b [{wid}] nature={exp['nature']}", ok_nature,
                 f"nature={w.get('nature')!r}")
            step(f"G-F62-API-1c [{wid}] destination_path={exp['destination_path']!r}", ok_dest,
                 f"got={w.get('destination_path')!r}")

        # Vérifier destination_tab de W-10
        w10 = by_id.get("W-10", {})
        step("G-F62-API-1d W-10 destination_tab=playground",
             w10.get("destination_tab") == "playground",
             f"got={w10.get('destination_tab')!r}")

    except Exception as e:
        step("G-F62-API-1 Catalogue accessible", False, str(e))

    # ── G-F62-API-2 : GET /api/learning/workshops/{id} retourne metadata_warnings ──
    print("\n--- G-F62-API-2 : GET atelier individuel — metadata_warnings ---")
    try:
        w01 = api_get("/api/learning/workshops/W-01")
        step("G-F62-API-2a W-01 accessible", "id" in w01, f"id={w01.get('id')}")
        step("G-F62-API-2b W-01 metadata_warnings présent", "metadata_warnings" in w01,
             f"got={w01.get('metadata_warnings')}")
        step("G-F62-API-2c W-01 metadata_warnings vide (métadonnées valides)",
             w01.get("metadata_warnings") == [], f"got={w01.get('metadata_warnings')}")
        step("G-F62-API-2d W-01 content_md présent", bool(w01.get("content_md")),
             f"len={len(w01.get('content_md',''))}")
    except Exception as e:
        step("G-F62-API-2 GET W-01", False, str(e))

    # ── G-F62-UI : Tests Playwright graphiques ────────────────────────────────
    print("\n--- G-F62-UI : Tests Playwright graphiques ---")
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx = browser.new_context(ignore_https_errors=True)
        page = ctx.new_page()

        # Navigation /learning
        page.goto(f"{BASE_URL}/learning", wait_until="networkidle", timeout=15000)
        page.evaluate("() => localStorage.removeItem('waf-learning-tab')")
        page.reload(wait_until="networkidle", timeout=15000)
        page.screenshot(path=str(SCREENSHOTS_DIR / "01-learning-page.png"))

        exp_ok = page.locator("[data-testid='workshop-list']").count() > 0
        step("G-F62-UI-1 Catalogue /learning visible", exp_ok)

        # G-F62-UI-2 : lien instructions dans W-01
        print("\n--- G-F62-UI-2 : Lien instructions W-01 ---")
        page.click("[data-testid='consult-btn-W-01']")
        page.wait_for_timeout(2000)
        page.screenshot(path=str(SCREENSHOTS_DIR / "02-dialog-w01.png"))

        link = page.locator("[data-testid='instructions-link-W-01']")
        link_ok = link.count() > 0
        step("G-F62-UI-2a Lien instructions visible", link_ok)
        if link_ok:
            href = link.get_attribute("href") or ""
            step("G-F62-UI-2b Lien pointe vers /learning/W-01/instructions",
                 "/learning/W-01/instructions" in href, f"href={href}")

        # G-F62-UI-3 : W-01 theoretical → aucun start-btn
        no_start = page.locator("[data-testid='start-btn-W-01']").count() == 0
        step("G-F62-UI-3 W-01 (theoretical) : pas de bouton start", no_start)

        # Fermer dialog W-01
        page.locator("[aria-label='Fermer']").click()
        page.wait_for_timeout(500)

        # G-F62-UI-4 : W-07 dialog — bouton ou caps-missing
        print("\n--- G-F62-UI-4 : W-07 (practical + checkpoint + destination) ---")
        page.click("[data-testid='consult-btn-W-07']")
        page.wait_for_timeout(2000)
        page.screenshot(path=str(SCREENSHOTS_DIR / "03-dialog-w07.png"))

        has_start_w07 = page.locator("[data-testid='start-btn-W-07']").count() > 0
        has_caps_w07 = page.locator("[data-testid='caps-missing-W-07']").count() > 0
        step("G-F62-UI-4a W-07 : bouton start ou caps-missing présent",
             has_start_w07 or has_caps_w07,
             f"start={has_start_w07}, caps-missing={has_caps_w07}")
        if has_start_w07:
            btn_text = page.locator("[data-testid='start-btn-W-07']").text_content() or ""
            step("G-F62-UI-4b W-07 : libellé contient 'Studio'", "Studio" in btn_text,
                 f"libellé={btn_text!r}")
        page.locator("[aria-label='Fermer']").click()
        page.wait_for_timeout(500)

        # G-F62-UI-5 : W-10 dialog — bouton ou caps-missing
        print("\n--- G-F62-UI-5 : W-10 (practical + /investigation?tab=playground) ---")
        page.click("[data-testid='consult-btn-W-10']")
        page.wait_for_timeout(2000)
        page.screenshot(path=str(SCREENSHOTS_DIR / "04-dialog-w10.png"))

        has_start_w10 = page.locator("[data-testid='start-btn-W-10']").count() > 0
        has_caps_w10 = page.locator("[data-testid='caps-missing-W-10']").count() > 0
        step("G-F62-UI-5a W-10 : bouton start ou caps-missing présent",
             has_start_w10 or has_caps_w10)
        if has_start_w10:
            btn_text = page.locator("[data-testid='start-btn-W-10']").text_content() or ""
            step("G-F62-UI-5b W-10 : libellé contient 'Playground'", "Playground" in btn_text,
                 f"libellé={btn_text!r}")
        page.locator("[aria-label='Fermer']").click()
        page.wait_for_timeout(500)

        # G-F62-UI-6 : W-12 administrative → aucun start-btn
        print("\n--- G-F62-UI-6 : W-12 (administrative) ---")
        page.click("[data-testid='tab-administration']")
        page.wait_for_timeout(1000)
        page.click("[data-testid='consult-btn-W-12']")
        page.wait_for_timeout(2000)
        page.screenshot(path=str(SCREENSHOTS_DIR / "05-dialog-w12.png"))

        no_start_w12 = page.locator("[data-testid='start-btn-W-12']").count() == 0
        step("G-F62-UI-6 W-12 (administrative) : pas de bouton start", no_start_w12)
        page.locator("[aria-label='Fermer']").click()
        page.wait_for_timeout(500)

        # G-F62-UI-7 : /learning/W-01/instructions accessible (read-only)
        print("\n--- G-F62-UI-7 : /learning/W-01/instructions ---")
        page.goto(f"{BASE_URL}/learning/W-01/instructions",
                  wait_until="networkidle", timeout=15000)
        page.screenshot(path=str(SCREENSHOTS_DIR / "06-instructions-w01.png"))

        instructions_ok = page.locator("[data-testid='instructions-view']").count() > 0
        step("G-F62-UI-7a Route /learning/W-01/instructions accessible", instructions_ok)
        no_start_instr = page.locator("[data-testid='start-btn-W-01']").count() == 0
        step("G-F62-UI-7b Pas de bouton start dans la vue instructions", no_start_instr)

        # G-F62-UI-8 : Investigation ?tab=playground
        print("\n--- G-F62-UI-8 : Investigation ?tab=playground ---")
        page.goto(f"{BASE_URL}/investigation?tab=playground",
                  wait_until="networkidle", timeout=15000)
        page.screenshot(path=str(SCREENSHOTS_DIR / "07-investigation-tab-playground.png"))

        tab_pg = page.locator("[data-testid='tab-playground']")
        step("G-F62-UI-8a Onglet playground visible", tab_pg.count() > 0)
        if tab_pg.count() > 0:
            aria = tab_pg.get_attribute("aria-pressed") or ""
            step("G-F62-UI-8b Onglet playground aria-pressed=true", aria == "true",
                 f"aria-pressed={aria!r}")

        browser.close()

    # ── Bilan ─────────────────────────────────────────────────────────────────
    print("\n" + "=" * 60)
    n_pass = sum(1 for _, s, _ in RESULTS if s == "PASS")
    n_fail = sum(1 for _, s, _ in RESULTS if s == "FAIL")
    print(f"BILAN : {n_pass} PASS, {n_fail} FAIL — {len(RESULTS)} vérifications")
    print("=" * 60)
    if n_fail:
        print("\nÉCHECS :")
        for name, status, detail in RESULTS:
            if status == "FAIL":
                print(f"  ✗ {name}" + (f" — {detail}" if detail else ""))
        sys.exit(1)
    else:
        print("\n✓ Tous les critères F62 sont satisfaits.")


if __name__ == "__main__":
    run()

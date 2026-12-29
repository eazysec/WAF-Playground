"""
F6 — Qualification graphique Learning Center (Playwright)
Vérifie : liste ateliers, WorkshopDialog, rendu Markdown, confirmation checkpoint.
Cible : https://${VM_IP}/learning
"""

import os
import re
import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

VM_IP = os.environ.get('VM_IP', '')
if not VM_IP: sys.exit('VM_IP non défini — sourcer exploitation/config.env')
_oct = r'(25[0-5]|2[0-4]\d|1\d{2}|[1-9]\d|\d)'
if not re.match(fr'^{_oct}(\.{_oct}){{3}}$', VM_IP): sys.exit(f'VM_IP invalide : {VM_IP!r}')
if not VM_IP.startswith('192.168.56.'): sys.exit(f'VM_IP hors réseau host-only : {VM_IP!r}')

BASE_URL = f"https://{VM_IP}"
SCREENSHOTS_DIR = Path(__file__).parent.parent / "docs/preuves/f6-learning-graphical"
SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)

RESULTS = []


def step(name: str, ok: bool, detail: str = "") -> None:
    status = "PASS" if ok else "FAIL"
    RESULTS.append((name, status, detail))
    marker = "✓" if ok else "✗"
    print(f"  {marker} [{status}] {name}" + (f" — {detail}" if detail else ""))


def run():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx = browser.new_context(ignore_https_errors=True)
        page = ctx.new_page()

        # C-F6-1 : Navigation vers /learning
        print("\n--- C-F6-1 : Navigation /learning ---")
        page.goto(f"{BASE_URL}/learning", wait_until="networkidle", timeout=15000)
        page.screenshot(path=str(SCREENSHOTS_DIR / "c-f6-1-learning-page.png"))
        title = page.title()
        ok = "apprentissage" in title.lower() or "learning" in title.lower()
        step("C-F6-1 Page /learning accessible", ok, f"title={title}")

        # C-F6-2 : Onglets Expérimentation et Administration visibles
        print("\n--- C-F6-2 : Onglets ---")
        has_exp_tab = page.locator("[data-testid='tab-experimentation']").count() > 0
        has_admin_tab = page.locator("[data-testid='tab-administration']").count() > 0
        step("C-F6-2a Onglet Expérimentation présent", has_exp_tab)
        step("C-F6-2b Onglet Administration présent", has_admin_tab)

        # C-F6-3 : Ateliers Expérimentation (tab actif par défaut)
        print("\n--- C-F6-3 : Liste ateliers Expérimentation ---")
        exp_count = page.locator("[data-testid^='workshop-W-']").count()
        step("C-F6-3a ≥7 ateliers dans onglet Expérimentation", exp_count >= 7, f"count={exp_count}")
        page.screenshot(path=str(SCREENSHOTS_DIR / "c-f6-3-experimentation-list.png"))

        # C-F6-4 : Ateliers Administration
        print("\n--- C-F6-4 : Ateliers Administration ---")
        page.click("[data-testid='tab-administration']")
        page.wait_for_timeout(1000)
        admin_count = page.locator("[data-testid^='workshop-W-']").count()
        step("C-F6-4a ≥1 atelier dans onglet Administration", admin_count >= 1, f"count={admin_count}")
        total = exp_count + admin_count
        step("C-F6-4b Total ≥8 ateliers (Expérimentation + Administration)", total >= 8, f"total={total}")
        page.screenshot(path=str(SCREENSHOTS_DIR / "c-f6-4-administration-list.png"))

        # Revenir à Expérimentation
        page.click("[data-testid='tab-experimentation']")
        page.wait_for_timeout(800)

        # C-F6-5 : WorkshopDialog W-01 s'ouvre
        print("\n--- C-F6-5 : WorkshopDialog W-01 ---")
        page.click("[data-testid='consult-btn-W-01']")
        page.wait_for_timeout(2000)
        # Le dialog est un div fixed (pas un <dialog> HTML)
        dialog_els = page.query_selector_all("[class*='fixed'][class*='z-50']")
        dialog_open = len(dialog_els) > 0
        step("C-F6-5a WorkshopDialog ouvert après clic Consulter W-01", dialog_open,
             f"{len(dialog_els)} élément(s) dialog trouvé(s)")
        page.screenshot(path=str(SCREENSHOTS_DIR / "c-f6-5-workshop-dialog-w01.png"))

        # C-F6-6 : Contenu Markdown rendu dans le dialog
        print("\n--- C-F6-6 : Rendu Markdown W-01 ---")
        h1_count = page.locator("h1, h2").count()
        p_count = page.locator("p").count()
        code_count = page.locator("pre, code").count()
        has_md = h1_count >= 2 and p_count >= 2
        step("C-F6-6a Markdown rendu (h1/h2 + paragraphes)", has_md,
             f"h1/h2={h1_count}, p={p_count}, code={code_count}")
        # Vérifier titre atelier dans le dialog
        dialog_title = page.locator("h2#radix-_r_g_, [id^='radix-']").first
        try:
            title_text = dialog_title.inner_text()
        except Exception:
            title_text = page.locator("h2").first.inner_text()
        step("C-F6-6b Titre atelier visible", len(title_text) > 0, f"titre='{title_text[:60]}'")

        # C-F6-7 : Bouton Démarrer visible dans W-01
        print("\n--- C-F6-7 : Bouton Démarrer W-01 ---")
        start_btn_w01 = page.locator("[data-testid='start-btn-W-01']")
        step("C-F6-7 Bouton 'Démarrer l'expérience' présent dans W-01",
             start_btn_w01.count() > 0)

        # Fermer dialog W-01
        page.keyboard.press("Escape")
        page.wait_for_timeout(500)

        # C-F6-8 : WorkshopDialog W-07 — confirmation checkpoint
        print("\n--- C-F6-8 : Confirmation checkpoint W-07 ---")
        page.click("[data-testid='consult-btn-W-07']")
        page.wait_for_timeout(2000)
        page.screenshot(path=str(SCREENSHOTS_DIR / "c-f6-8-workshop-dialog-w07.png"))
        step("C-F6-8a Dialog W-07 ouvert", page.locator("[data-testid='start-btn-W-07']").count() > 0)

        # Cliquer Démarrer l'expérience → confirmation doit apparaître
        page.click("[data-testid='start-btn-W-07']")
        page.wait_for_timeout(2000)
        body_text = page.inner_text("body")
        has_confirm = "Cette action restaure" in body_text
        step("C-F6-8b 'Cette action restaure' visible après clic Démarrer",
             has_confirm)
        page.screenshot(path=str(SCREENSHOTS_DIR / "c-f6-8b-confirmation.png"))

        # C-F6-9 : Bouton Annuler masque la confirmation
        print("\n--- C-F6-9 : Annuler masque la confirmation ---")
        cancel_btn = page.locator("button:has-text('Annuler')")
        step("C-F6-9a Bouton Annuler présent", cancel_btn.count() > 0)
        if cancel_btn.count() > 0:
            cancel_btn.first.click()
            page.wait_for_timeout(500)
            body_text2 = page.inner_text("body")
            confirm_gone = "Cette action restaure" not in body_text2
            step("C-F6-9b Confirmation disparaît après Annuler", confirm_gone)
            page.screenshot(path=str(SCREENSHOTS_DIR / "c-f6-9-after-cancel.png"))

        # Fermeture
        ctx.close()
        browser.close()


def main():
    print(f"F6 — Qualification graphique Learning Center")
    print(f"Cible : {BASE_URL}/learning")
    print(f"Screenshots : {SCREENSHOTS_DIR}")
    print("=" * 60)

    try:
        run()
    except Exception as e:
        print(f"\nErreur fatale : {e}")
        import traceback; traceback.print_exc()

    print("\n" + "=" * 60)
    print("RÉSUMÉ :")
    passed = sum(1 for _, s, _ in RESULTS if s == "PASS")
    failed = sum(1 for _, s, _ in RESULTS if s == "FAIL")
    for name, status, detail in RESULTS:
        marker = "✓" if status == "PASS" else "✗"
        print(f"  {marker} [{status}] {name}" + (f" ({detail})" if detail else ""))
    print(f"\n{passed} PASS / {failed} FAIL")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())

import { test, expect } from '@playwright/test'

test.describe('F54 — Onglets Expérimentation/Administration dans /learning', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/learning')
    await page.evaluate(() => localStorage.removeItem('waf-learning-tab'))
    await page.reload()
  })

  test('Onglet Expérimentation actif par défaut', async ({ page }) => {
    const tabExp = page.getByTestId('tab-experimentation')
    const tabAdmin = page.getByTestId('tab-administration')
    await expect(tabExp).toBeVisible()
    await expect(tabAdmin).toBeVisible()
    await expect(tabExp).toHaveAttribute('aria-selected', 'true')
    await expect(tabAdmin).toHaveAttribute('aria-selected', 'false')
  })

  test('Onglet Expérimentation affiche le catalogue', async ({ page }) => {
    await expect(page.getByTestId('workshop-list')).toBeVisible()
    await expect(page.getByTestId('admin-workshops-section')).not.toBeVisible()
  })

  test('Basculer sur Administration cache le catalogue et affiche W-12', async ({ page }) => {
    // Attendre que les ateliers soient chargés (onglet Expérimentation) avant de basculer
    await expect(page.getByTestId('workshop-list')).toBeVisible({ timeout: 15_000 })
    await page.getByTestId('tab-administration').click()
    await expect(page.getByTestId('tab-administration')).toHaveAttribute('aria-selected', 'true')
    await expect(page.getByTestId('workshop-list')).not.toBeVisible()
    await expect(page.getByTestId('admin-workshops-section')).toBeVisible()
    await expect(page.getByTestId('admin-workshop-W-12')).toBeVisible()
  })

  test('localStorage persiste le tab entre rechargements', async ({ page }) => {
    await page.getByTestId('tab-administration').click()
    await page.reload()
    await expect(page.getByTestId('tab-administration')).toHaveAttribute('aria-selected', 'true')
    await expect(page.getByTestId('admin-workshops-section')).toBeVisible()
  })
})

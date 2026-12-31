import { defineConfig, devices } from '@playwright/test'

function resolveBaseUrl(): string {
  if (process.env.PW_BASE_URL) return process.env.PW_BASE_URL
  const ip = process.env.VM_IP
  if (!ip) throw new Error('PW_BASE_URL ou VM_IP requis — sourcer exploitation/config.env')
  if (!/^(25[0-5]|2[0-4]\d|1\d{2}|[1-9]\d|\d)(\.(25[0-5]|2[0-4]\d|1\d{2}|[1-9]\d|\d)){3}$/.test(ip))
    throw new Error(`VM_IP invalide : '${ip}'`)
  if (!ip.startsWith('192.168.56.')) throw new Error(`VM_IP hors réseau host-only : '${ip}'`)
  return `https://${ip}`
}

export default defineConfig({
  testDir: './e2e',
  fullyParallel: false,
  forbidOnly: !!process.env.CI,
  retries: 0,
  reporter: 'list',
  use: {
    baseURL: resolveBaseUrl(),
    ignoreHTTPSErrors: true,
    reducedMotion: 'reduce',
  },
  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'] },
    },
  ],
})

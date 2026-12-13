import { ShieldX } from 'lucide-react'

interface BlockingBannerProps {
  message: string
  detail?: string
}

/**
 * BlockingBanner — bannière rouge bloquante affichée quand l'isolation n'est pas PASS.
 * Désactive visuellement et sémantiquement les actions dangereuses sur la page.
 */
export function BlockingBanner({ message, detail }: BlockingBannerProps) {
  return (
    <div
      role="alert"
      aria-live="assertive"
      className="flex items-start gap-3 rounded-md border border-red-700/60 bg-red-950/60 px-4 py-3 text-sm"
    >
      <ShieldX
        size={18}
        className="mt-0.5 shrink-0 text-[var(--color-sev-critical)]"
        aria-hidden="true"
      />
      <div>
        <p className="font-semibold text-[var(--color-sev-critical)]">{message}</p>
        {detail && (
          <p className="mt-1 text-[var(--color-text-secondary)]">{detail}</p>
        )}
      </div>
    </div>
  )
}

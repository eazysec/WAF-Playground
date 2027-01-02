import { NavLink } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import {
  type LucideIcon,
  LayoutDashboard,
  Shield,
  FlaskConical,
  Rocket,
  Activity,
  List,
  Search,
  BarChart2,
  Code2,
  BookOpen,
  FileText,
  Plug,
  Settings,
  CheckSquare,
  ChevronsLeft,
  ChevronsRight,
  HelpCircle,
} from 'lucide-react'
import { cn } from '@/lib/utils'

interface NavItem {
  labelKey: string
  to: string
  icon: LucideIcon
}

const NAV_ITEMS: NavItem[] = [
  { labelKey: 'nav.dashboard',     to: '/',              icon: LayoutDashboard },
  { labelKey: 'nav.security_health', to: '/engines',      icon: Shield },
  { labelKey: 'nav.scenarios',     to: '/scenarios',     icon: FlaskConical },
  { labelKey: 'nav.campaigns',     to: '/campaigns',     icon: Rocket },
  { labelKey: 'nav.live_monitor',  to: '/monitor',       icon: Activity },
  { labelKey: 'nav.events',        to: '/events',        icon: List },
  { labelKey: 'nav.investigation', to: '/investigation', icon: Search },
  { labelKey: 'nav.benchmark',     to: '/benchmark',     icon: BarChart2 },
  { labelKey: 'nav.rule_lab',      to: '/rule-lab',      icon: Code2 },
  { labelKey: 'nav.learning',      to: '/learning',      icon: BookOpen },
  { labelKey: 'nav.reports',       to: '/reports',       icon: FileText },
  { labelKey: 'nav.adapters',      to: '/adapters',      icon: Plug },
  { labelKey: 'nav.checkpoints',   to: '/checkpoints',   icon: CheckSquare },
  { labelKey: 'nav.settings',      to: '/settings',      icon: Settings },
]

interface SidebarProps {
  collapsed: boolean
  onToggle: () => void
}

export function Sidebar({ collapsed, onToggle }: SidebarProps) {
  const { t } = useTranslation('ui')

  const toggleLabel = collapsed
    ? t('nav.sidebar_expand', { defaultValue: 'Développer le menu' })
    : t('nav.sidebar_collapse', { defaultValue: 'Réduire le menu' })

  return (
    <nav
      aria-label={t('nav.main_nav', { defaultValue: 'Navigation principale' })}
      className={cn(
        'fixed left-0 top-0 z-40 flex h-screen flex-col border-r border-[var(--color-border)] bg-[var(--color-bg-surface)]',
        'motion-safe:transition-[width] duration-200',
        collapsed ? 'w-14' : 'w-60',
      )}
    >
      {/* En-tête */}
      <div className="flex h-14 items-center justify-between px-3 border-b border-[var(--color-border)]">
        {!collapsed && (
          <span className="text-sm font-semibold text-[var(--color-text-primary)] truncate">
            WAF Playground
          </span>
        )}
        <button
          onClick={onToggle}
          aria-label={toggleLabel}
          aria-expanded={!collapsed}
          className="ml-auto rounded p-1 text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)] hover:bg-[var(--color-bg-elevated)]"
        >
          {collapsed
            ? <ChevronsRight size={16} aria-hidden={true} />
            : <ChevronsLeft size={16} aria-hidden={true} />}
        </button>
      </div>

      {/* Liens */}
      <ul className="flex-1 overflow-y-auto py-2" role="list">
        {NAV_ITEMS.map(({ labelKey, to, icon: Icon }) => {
          const label = t(labelKey)
          return (
            <li key={to}>
              <NavLink
                to={to}
                end={to === '/'}
                aria-label={collapsed ? label : undefined}
                title={collapsed ? label : undefined}
                className={({ isActive }) =>
                  cn(
                    'flex items-center gap-3 px-3 py-2 text-sm rounded mx-1 my-0.5',
                    'text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)] hover:bg-[var(--color-bg-elevated)]',
                    isActive && 'text-[var(--color-accent)] bg-[var(--color-bg-elevated)] font-medium',
                  )
                }
              >
                <Icon size={16} aria-hidden={true} className="shrink-0" />
                {!collapsed && <span className="truncate">{label}</span>}
              </NavLink>
            </li>
          )
        })}
      </ul>

      {/* Section basse : Aide et dépannage (transversale, toujours visible) */}
      <div className="border-t border-[var(--color-border)] py-2" data-testid="sidebar-help-section">
        {(() => {
          const label = t('nav.help', { defaultValue: 'Aide et dépannage' })
          return (
            <NavLink
              to="/help"
              aria-label={collapsed ? label : undefined}
              title={collapsed ? label : undefined}
              data-testid="sidebar-help-link"
              className={({ isActive }) =>
                cn(
                  'flex items-center gap-3 px-3 py-2 text-sm rounded mx-1 my-0.5',
                  'text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)] hover:bg-[var(--color-bg-elevated)]',
                  isActive && 'text-[var(--color-accent)] bg-[var(--color-bg-elevated)] font-medium',
                )
              }
            >
              <HelpCircle size={16} aria-hidden={true} className="shrink-0" />
              {!collapsed && <span className="truncate">{label}</span>}
            </NavLink>
          )
        })()}
      </div>

    </nav>
  )
}

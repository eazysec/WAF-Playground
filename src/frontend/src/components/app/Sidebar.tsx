import { NavLink } from 'react-router-dom'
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
  ChevronsLeft,
  ChevronsRight,
} from 'lucide-react'
import { cn } from '@/lib/utils'

interface NavItem {
  label: string
  to: string
  icon: LucideIcon
}

const NAV_ITEMS: NavItem[] = [
  { label: 'Dashboard',    to: '/',            icon: LayoutDashboard },
  { label: 'WAF Engines',  to: '/engines',     icon: Shield },
  { label: 'Scenarios',    to: '/scenarios',   icon: FlaskConical },
  { label: 'Campaigns',    to: '/campaigns',   icon: Rocket },
  { label: 'Live Monitor', to: '/monitor',     icon: Activity },
  { label: 'Events',       to: '/events',      icon: List },
  { label: 'Investigation',to: '/investigation', icon: Search },
  { label: 'Benchmark',    to: '/benchmark',   icon: BarChart2 },
  { label: 'Rule Lab',     to: '/rule-lab',    icon: Code2 },
  { label: 'Learning',     to: '/learning',    icon: BookOpen },
  { label: 'Reports',      to: '/reports',     icon: FileText },
  { label: 'Adapters',     to: '/adapters',    icon: Plug },
  { label: 'Settings',     to: '/settings',    icon: Settings },
]

interface SidebarProps {
  collapsed: boolean
  onToggle: () => void
}

export function Sidebar({ collapsed, onToggle }: SidebarProps) {

  return (
    <nav
      aria-label="Navigation principale"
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
          aria-label={collapsed ? 'Déplier la navigation' : 'Réduire la navigation'}
          className="ml-auto rounded p-1 text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)] hover:bg-[var(--color-bg-elevated)]"
        >
          {collapsed
            ? <ChevronsRight size={16} aria-hidden={true} />
            : <ChevronsLeft size={16} aria-hidden={true} />}
        </button>
      </div>

      {/* Liens */}
      <ul className="flex-1 overflow-y-auto py-2" role="list">
        {NAV_ITEMS.map(({ label, to, icon: Icon }) => (
          <li key={to}>
            <NavLink
              to={to}
              end={to === '/'}
              className={({ isActive }) =>
                cn(
                  'flex items-center gap-3 px-3 py-2 text-sm rounded mx-1 my-0.5',
                  'text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)] hover:bg-[var(--color-bg-elevated)]',
                  isActive && 'text-[var(--color-accent)] bg-[var(--color-bg-elevated)] font-medium',
                )
              }
              aria-current={undefined}
            >
              <Icon size={16} aria-hidden={true} className="shrink-0" />
              {!collapsed && <span className="truncate">{label}</span>}
            </NavLink>
          </li>
        ))}
      </ul>
    </nav>
  )
}

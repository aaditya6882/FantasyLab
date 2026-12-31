import { useEffect, useRef, useState, type KeyboardEvent } from 'react'
import { ChevronDown, Menu, PanelsTopLeft, X } from 'lucide-react'
import { Link, useLocation } from 'react-router-dom'
import { getPlayerPredictions } from '../../api/predictions'

type NavItem = { label: string; description: string; to: string }
type NavGroup = { id: string; label: string; items: NavItem[] }

const NAV_GROUPS: NavGroup[] = [
  {
    id: 'scouting', label: 'Scouting', items: [
      { label: 'Player Analysis', description: 'Form, expected points and fixtures', to: '/player-analysis' },
      { label: 'Player comparison', description: 'Compare players head to head', to: '/coming-soon?page=Player+comparison' },
    ],
  },
  {
    id: 'matchweek', label: 'Matchweek tools', items: [
      { label: 'Squad optimiser', description: 'Find a strong squad and starting XI', to: '/coming-soon?page=Squad+optimiser' },
      { label: 'Transfer planner', description: 'Plan moves across future gameweeks', to: '/coming-soon?page=Transfer+planner' },
      { label: 'Captain selection', description: 'Compare captain options', to: '/coming-soon?page=Captain+selection' },
      { label: 'Fixture analysis', description: 'Review upcoming fixtures', to: '/coming-soon?page=Fixture+analysis' },
    ],
  },
  {
    id: 'analytics', label: 'Analytics', items: [
      { label: 'Performance analysis', description: 'Review points and rank', to: '/coming-soon?page=Performance+analysis' },
      { label: 'AI insights', description: 'See the reasons behind recommendations', to: '/coming-soon?page=AI+insights' },
    ],
  },
  {
    id: 'account', label: 'Account', items: [
      { label: 'My team', description: 'Manage your lineup and bench', to: '/coming-soon?page=My+team' },
      { label: 'Settings', description: 'Manage preferences and appearance', to: '/settings' },
    ],
  },
]

interface AppNavbarProps {
  gameweek: number
  currentGameweek?: number | null
  gameweeks?: number[]
  onGameweekChange: (gameweek: number) => void
}

export function AppNavbar({ gameweek, currentGameweek, gameweeks }: AppNavbarProps) {
  const location = useLocation()
  const [openMenu, setOpenMenu] = useState<string | null>(null)
  const [mobileOpen, setMobileOpen] = useState(false)
  const navRef = useRef<HTMLElement>(null)

  const isActive = (group: NavGroup) => group.id === 'scouting'
    ? location.pathname.startsWith('/player-analysis') || location.pathname === '/'
    : group.id === 'account' && location.pathname === '/settings'

  useEffect(() => {
    function handleDocumentKeyDown(event: globalThis.KeyboardEvent) {
      if (event.key === 'Escape') {
        setOpenMenu(null)
        setMobileOpen(false)
      }
    }

    function handlePointerDown(event: MouseEvent) {
      if (navRef.current && !navRef.current.contains(event.target as Node)) setOpenMenu(null)
    }

    document.addEventListener('keydown', handleDocumentKeyDown)
    document.addEventListener('mousedown', handlePointerDown)
    return () => {
      document.removeEventListener('keydown', handleDocumentKeyDown)
      document.removeEventListener('mousedown', handlePointerDown)
    }
  }, [])

  const handleGroupKeyDown = (event: KeyboardEvent<HTMLButtonElement>, group: NavGroup) => {
    if (event.key === 'ArrowDown') {
      event.preventDefault()
      setOpenMenu(group.id)
      const menu = event.currentTarget.parentElement
      window.requestAnimationFrame(() => {
        menu?.querySelector<HTMLElement>('[role="menuitem"]')?.focus()
      })
    }
  }

  const handleMenuKeyDown = (event: KeyboardEvent<HTMLButtonElement | HTMLAnchorElement>) => {
    const menu = event.currentTarget.closest('[role="menu"]')
    if (!menu) return
    const items = Array.from(menu.querySelectorAll<HTMLElement>('[role="menuitem"]'))
    const index = items.indexOf(event.currentTarget)
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault()
      const direction = event.key === 'ArrowDown' ? 1 : -1
      items[(index + direction + items.length) % items.length]?.focus()
    } else if (event.key === 'Escape') {
      setOpenMenu(null)
      menu.parentElement?.querySelector<HTMLButtonElement>('button[aria-haspopup="menu"]')?.focus()
    }
  }

  const [resolvedCurrentGw, setResolvedCurrentGw] = useState<number | null>(currentGameweek ?? null)

  useEffect(() => {
    if (currentGameweek) {
      setResolvedCurrentGw(currentGameweek)
      return
    }
    let active = true
    getPlayerPredictions()
      .then((data) => {
        if (!active) return
        if (data.currentGameweek) {
          setResolvedCurrentGw(data.currentGameweek)
        } else if (data.gameweeks.length > 0) {
          setResolvedCurrentGw(Math.max(1, Math.min(...data.gameweeks) - 1))
        }
      })
      .catch(() => {})
    return () => { active = false }
  }, [currentGameweek])

  const displayGameweek =
    resolvedCurrentGw ??
    (gameweeks && gameweeks.length > 0 ? Math.max(1, Math.min(...gameweeks) - 1) : (gameweek > 0 ? gameweek : null))

  return (
    <header ref={navRef} className="sticky top-0 z-30 border-b border-[var(--fl-border)] bg-[var(--fl-surface)]">
      <div className="mx-auto flex h-[72px] max-w-[1440px] items-center gap-1.5 px-3 sm:gap-3 sm:px-6 xl:px-8">
        <Link to="/" className="flex shrink-0 items-center gap-2.5 text-[var(--fl-text)] no-underline" aria-label="FantasyLab home">
          <span className="grid size-8 place-items-center rounded-md bg-[var(--fl-nav-active)] text-[var(--fl-accent)]"><PanelsTopLeft aria-hidden="true" className="size-4" /></span>
          <span className="font-heading text-base font-semibold tracking-tight sm:text-lg">FantasyLab</span>
        </Link>

        <nav aria-label="Main navigation" className="ml-3 hidden min-w-0 flex-1 items-center gap-1 lg:flex">
          <Link
            to="/coming-soon?page=Dashboard"
            aria-current={location.pathname === '/coming-soon' && location.search === '?page=Dashboard' ? 'page' : undefined}
            className={`shrink-0 rounded-md px-3 py-2.5 text-sm no-underline transition-colors ${location.pathname === '/coming-soon' && location.search === '?page=Dashboard' ? 'bg-[var(--fl-nav-active)] font-semibold text-[var(--fl-accent)]' : 'text-[var(--fl-secondary)] hover:bg-[var(--fl-surface-2)] hover:text-[var(--fl-text)]'}`}
          >Dashboard</Link>
          {NAV_GROUPS.map((group) => {
            const active = isActive(group)
            const expanded = openMenu === group.id
            const [resolvedCurrentGw, setResolvedCurrentGw] = useState<number | null>(currentGameweek ?? null)

  useEffect(() => {
    if (currentGameweek) {
      setResolvedCurrentGw(currentGameweek)
      return
    }
    let active = true
    getPlayerPredictions()
      .then((data) => {
        if (!active) return
        if (data.currentGameweek) {
          setResolvedCurrentGw(data.currentGameweek)
        } else if (data.gameweeks.length > 0) {
          setResolvedCurrentGw(Math.max(1, Math.min(...data.gameweeks) - 1))
        }
      })
      .catch(() => {})
    return () => { active = false }
  }, [currentGameweek])

  const displayGameweek =
    resolvedCurrentGw ??
    (gameweeks && gameweeks.length > 0 ? Math.max(1, Math.min(...gameweeks) - 1) : (gameweek > 0 ? gameweek : null))

  return (
              <div key={group.id} className="relative shrink-0">
                <button
                  type="button"
                  aria-expanded={expanded}
                  aria-haspopup="menu"
                  onClick={() => setOpenMenu(expanded ? null : group.id)}
                  onKeyDown={(event) => handleGroupKeyDown(event, group)}
                  className={`flex items-center gap-1.5 rounded-md px-3 py-2.5 text-sm transition-colors ${active ? 'bg-[var(--fl-nav-active)] font-semibold text-[var(--fl-accent)]' : 'text-[var(--fl-secondary)] hover:bg-[var(--fl-surface-2)] hover:text-[var(--fl-text)]'}`}
                >
                  {group.label}<ChevronDown aria-hidden="true" className={`size-3.5 transition-transform ${expanded ? 'rotate-180' : ''}`} />
                </button>
                {expanded && (
                  <div role="menu" aria-label={group.label} className="absolute left-0 top-full z-40 mt-2 w-72 rounded-lg border border-[var(--fl-border)] bg-[var(--fl-surface)] p-2 shadow-lg">
                    <p className="px-2 pb-1 pt-2 text-[10px] font-semibold uppercase tracking-[.12em] text-[var(--fl-secondary)]">{group.label}</p>
                    {group.items.map((item) => {
                      const itemActive = location.pathname === item.to || (item.label === 'Player Analysis' && isActive(group))
                      const [resolvedCurrentGw, setResolvedCurrentGw] = useState<number | null>(currentGameweek ?? null)

  useEffect(() => {
    if (currentGameweek) {
      setResolvedCurrentGw(currentGameweek)
      return
    }
    let active = true
    getPlayerPredictions()
      .then((data) => {
        if (!active) return
        if (data.currentGameweek) {
          setResolvedCurrentGw(data.currentGameweek)
        } else if (data.gameweeks.length > 0) {
          setResolvedCurrentGw(Math.max(1, Math.min(...data.gameweeks) - 1))
        }
      })
      .catch(() => {})
    return () => { active = false }
  }, [currentGameweek])

  const displayGameweek =
    resolvedCurrentGw ??
    (gameweeks && gameweeks.length > 0 ? Math.max(1, Math.min(...gameweeks) - 1) : (gameweek > 0 ? gameweek : null))

  return (
                          <Link
                            key={item.label}
                            role="menuitem"
                            to={item.to}
                            aria-current={itemActive ? 'page' : undefined}
                            onClick={() => setOpenMenu(null)}
                            onKeyDown={handleMenuKeyDown}
                            className={`block rounded-md px-2 py-2 no-underline ${itemActive ? 'bg-[var(--fl-nav-active)]' : 'hover:bg-[var(--fl-surface-2)]'}`}
                          >
                            <span className="block text-sm font-medium text-[var(--fl-text)]">{item.label}</span>
                            <span className="mt-0.5 block text-xs text-[var(--fl-secondary)]">{item.description}</span>
                          </Link>
                      )
                    })}
                  </div>
                )}
              </div>
            )
          })}
        </nav>

        <div className="ml-auto flex shrink-0 items-center gap-2 sm:gap-2.5">
          <span className="rounded-md bg-[var(--fl-accent)] px-3 py-2 text-xs font-semibold text-[var(--fl-accent-contrast)]">
            {displayGameweek ? `Current Gameweek ${displayGameweek}` : 'Loading GW…'}
          </span>
          <button
            type="button"
            onClick={() => setMobileOpen((open) => !open)}
            aria-expanded={mobileOpen}
            aria-label={mobileOpen ? 'Close navigation menu' : 'Open navigation menu'}
            className="grid size-9 shrink-0 place-items-center rounded-md border border-[var(--fl-border)] bg-[var(--fl-surface)] text-[var(--fl-text)] lg:hidden"
          >{mobileOpen ? <X className="size-4" /> : <Menu className="size-4" />}</button>
        </div>
      </div>

      {mobileOpen && (
        <div className="border-t border-[var(--fl-border)] bg-[var(--fl-surface)] px-4 py-4 lg:hidden">
          <div className="grid gap-3 sm:grid-cols-2">
            {NAV_GROUPS.map((group) => (
              <section key={group.id} aria-label={group.label} className="rounded-md border border-[var(--fl-border)] p-3">
                <h2 className="font-sans text-xs font-semibold text-[var(--fl-secondary)]">{group.label}</h2>
                <ul className="mt-2 space-y-1">
                  {group.items.map((item) => (
                    <li key={item.label}>
                      <Link
                        to={item.to}
                        onClick={() => setMobileOpen(false)}
                        aria-current={location.pathname === item.to ? 'page' : undefined}
                        className="block rounded px-2 py-2 text-sm text-[var(--fl-text)] no-underline hover:bg-[var(--fl-surface-2)]"
                      >{item.label}</Link>
                    </li>
                  ))}
                </ul>
              </section>
            ))}
          </div>
          <div className="mt-4 flex items-center gap-3 border-t border-[var(--fl-border)] pt-3 sm:hidden">
            <Link
              to="/coming-soon?page=My+team"
              className="ml-auto rounded-md px-2 py-2 text-sm text-[var(--fl-text)] no-underline hover:bg-[var(--fl-surface-2)]"
            >My team · AA</Link>
          </div>
        </div>
      )}
    </header>
  )
}

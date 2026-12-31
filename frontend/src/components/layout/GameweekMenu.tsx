import { useEffect, useRef, useState, type KeyboardEvent } from 'react'
import { ChevronDown } from 'lucide-react'
import { MOCK_GAMEWEEKS } from '../../api/predictions'

type GameweekMenuProps = {
  value: number
  gameweeks?: number[]
  onChange: (gameweek: number) => void
}

export function GameweekMenu({ value, gameweeks = MOCK_GAMEWEEKS, onChange }: GameweekMenuProps) {
  const [open, setOpen] = useState(false)
  const rootRef = useRef<HTMLDivElement>(null)
  const availableGameweeks = gameweeks.length > 0 ? gameweeks : MOCK_GAMEWEEKS

  useEffect(() => {
    function closeOutside(event: MouseEvent) {
      if (rootRef.current && !rootRef.current.contains(event.target as Node)) setOpen(false)
    }
    document.addEventListener('mousedown', closeOutside)
    return () => document.removeEventListener('mousedown', closeOutside)
  }, [])

  function handleMenuKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    const items = Array.from(event.currentTarget.querySelectorAll<HTMLButtonElement>('[role="menuitemradio"]'))
    const index = items.indexOf(document.activeElement as HTMLButtonElement)
    if (event.key === 'Escape') {
      setOpen(false)
      rootRef.current?.querySelector('button')?.focus()
    } else if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault()
      const direction = event.key === 'ArrowDown' ? 1 : -1
      items[(index + direction + items.length) % items.length]?.focus()
    }
  }

  return (
    <div ref={rootRef} className="relative">
      <button
        type="button"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-label={`Gameweek ${value}`}
        onClick={() => setOpen((current) => !current)}
        onKeyDown={(event) => {
          if ((event.key === 'ArrowDown' || event.key === 'Enter' || event.key === ' ') && !open) {
            event.preventDefault()
            setOpen(true)
            window.requestAnimationFrame(() => rootRef.current?.querySelector<HTMLButtonElement>('[role="menuitemradio"]')?.focus())
          }
        }}
        className="flex h-9 items-center gap-2 rounded-md border border-transparent bg-[var(--fl-accent)] px-2.5 text-sm font-semibold text-[var(--fl-accent-contrast)] shadow-sm hover:brightness-95"
      >
        Gameweek {value}<ChevronDown aria-hidden="true" className={`size-3.5 transition-transform ${open ? 'rotate-180' : ''}`} />
      </button>
      {open && (
        <div role="menu" aria-label="Choose gameweek" onKeyDown={handleMenuKeyDown} className="absolute right-0 top-full z-50 mt-2 min-w-40 rounded-lg border border-[var(--fl-border)] bg-[var(--fl-surface)] p-1.5 shadow-lg">
          {availableGameweeks.map((gameweek) => (
            <button
              key={gameweek}
              type="button"
              role="menuitemradio"
              aria-checked={value === gameweek}
              onClick={() => {
                onChange(gameweek)
                setOpen(false)
              }}
              className={`block w-full rounded-md px-3 py-2 text-left text-sm transition-colors ${value === gameweek ? 'bg-[var(--fl-nav-active)] font-semibold text-[var(--fl-accent)]' : 'text-[var(--fl-text)] hover:bg-[var(--fl-accent)] hover:text-[var(--fl-accent-contrast)]'}`}
            >Gameweek {gameweek}</button>
          ))}
        </div>
      )}
    </div>
  )
}

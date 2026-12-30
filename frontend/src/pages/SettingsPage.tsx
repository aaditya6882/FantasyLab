import { Moon, Sun } from 'lucide-react'
import { useTheme } from '../context/ThemeContext'

export default function SettingsPage() {
  const { theme, setTheme } = useTheme()

  return (
    <div className="mx-auto max-w-6xl space-y-5 pb-8 pt-4 sm:pt-7">
      <header>
        <p className="text-xs font-semibold uppercase tracking-[0.12em] text-[var(--fl-secondary)]">ACCOUNT / PREFERENCES</p>
        <h1 className="mt-2 text-3xl text-[var(--fl-text)] sm:text-4xl">Settings</h1>
        <p className="mt-2 text-sm text-[var(--fl-secondary)]">Choose how FantasyLab looks on this device.</p>
      </header>

      <section className="max-w-2xl rounded-lg border border-[var(--fl-border)] bg-[var(--fl-surface)] p-5 sm:p-6" aria-labelledby="appearance-heading">
        <h2 id="appearance-heading" className="text-xl text-[var(--fl-text)]">Appearance</h2>
        <p className="mt-1 text-sm text-[var(--fl-secondary)]">Select a light or dark theme.</p>
        <div className="mt-5 grid gap-3 sm:grid-cols-2" role="group" aria-label="Color theme">
          <button
            type="button"
            aria-pressed={theme === 'light'}
            onClick={() => setTheme('light')}
            className={`flex min-h-14 items-center gap-3 rounded-md border px-4 text-sm font-medium transition-colors ${theme === 'light' ? 'border-[var(--fl-accent)] bg-[var(--fl-nav-active)] text-[var(--fl-accent)]' : 'border-[var(--fl-border)] bg-[var(--fl-surface)] text-[var(--fl-text)] hover:bg-[var(--fl-surface-2)]'}`}
          >
            <Sun aria-hidden="true" className="size-4" /> Light mode
          </button>
          <button
            type="button"
            aria-pressed={theme === 'dark'}
            onClick={() => setTheme('dark')}
            className={`flex min-h-14 items-center gap-3 rounded-md border px-4 text-sm font-medium transition-colors ${theme === 'dark' ? 'border-[var(--fl-accent)] bg-[var(--fl-nav-active)] text-[var(--fl-accent)]' : 'border-[var(--fl-border)] bg-[var(--fl-surface)] text-[var(--fl-text)] hover:bg-[var(--fl-surface-2)]'}`}
          >
            <Moon aria-hidden="true" className="size-4" /> Dark mode
          </button>
        </div>
      </section>
    </div>
  )
}

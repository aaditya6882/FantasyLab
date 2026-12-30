import type { PositionFilter } from '../../types/predictions'
import type { RefObject } from 'react'

const positions: PositionFilter[] = ['ALL', 'GK', 'DEF', 'MID', 'FWD']

type PredictionFiltersProps = {
  search: string
  position: PositionFilter
  searchInputRef: RefObject<HTMLInputElement | null>
  onSearchChange: (value: string) => void
  onPositionChange: (position: PositionFilter) => void
}

export default function PredictionFilters({ search, position, searchInputRef, onSearchChange, onPositionChange }: PredictionFiltersProps) {
  return (
    <>
      <div className="flex flex-col gap-4 border-b border-[var(--fl-border)] px-5 py-5 sm:flex-row sm:items-center sm:justify-between sm:px-6">
        <div>
          <p className="text-xs font-semibold tracking-widest text-[var(--fl-accent)]">BACK-TEST RESULTS</p>
          <h2 id="board-title" className="mt-1 text-xl font-semibold text-[var(--fl-text)]">Player results</h2>
          <p className="mt-1 text-xs text-[var(--fl-secondary)]">Ranked by expected points, with the 80% range.</p>
        </div>
        <label className="relative block w-full sm:w-64">
          <span className="sr-only">Search players (press slash to focus)</span>
          <input
            ref={searchInputRef}
            type="search"
            value={search}
            onChange={(event) => onSearchChange(event.target.value)}
            placeholder="Search players"
            aria-label="Search players (press slash to focus)"
            className="h-10 w-full rounded-md border border-[var(--fl-border)] bg-[var(--fl-page)] px-3 text-sm text-[var(--fl-text)] placeholder:text-[var(--fl-secondary)]"
          />
        </label>
      </div>

      <div className="flex gap-1 overflow-x-auto border-b border-[var(--fl-border)] px-5 py-3 sm:px-6" role="group" aria-label="Filter by position">
        {positions.map((item) => (
          <button
            key={item}
            type="button"
            aria-pressed={position === item}
            onClick={() => onPositionChange(item)}
            className={`shrink-0 rounded-md px-3 py-2 text-xs transition-colors ${position === item ? 'bg-[var(--fl-surface-2)] font-semibold text-[var(--fl-accent)]' : 'text-[var(--fl-secondary)] hover:bg-[var(--fl-surface-2)]'}`}
          >
            {item === 'ALL' ? 'All players' : item}
          </button>
        ))}
      </div>
    </>
  )
}

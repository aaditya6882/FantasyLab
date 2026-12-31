import type { PlayerPrediction } from '../../types/predictions'
import { formatNumber } from '../../utils/numberFormat'
import { Link } from 'react-router-dom'

type PredictionTableProps = {
  predictions: PlayerPrediction[]
  allPlayerIds?: string[]
  loading: boolean
  error: string
  blankGameweek: boolean
  hasPredictions: boolean
  page: number
  totalPages: number
  totalCount: number
  onPageChange: (page: number) => void
  onRetry: () => void
}

export default function PredictionTable({
  predictions,
  allPlayerIds,
  loading,
  error,
  blankGameweek,
  hasPredictions,
  page,
  totalPages,
  totalCount,
  onPageChange,
  onRetry,
}: PredictionTableProps) {
  const playerIds = allPlayerIds ?? predictions.map((p) => p.id)

  return (
    <div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[640px] border-collapse text-left text-sm">
          <thead className="bg-[var(--fl-surface-2)] text-xs text-[var(--fl-secondary)]">
            <tr>
              <ColumnHeading>PLAYER</ColumnHeading>
              <ColumnHeading>POSITION</ColumnHeading>
              <ColumnHeading>UPCOMING FIXTURE</ColumnHeading>
              <ColumnHeading>NEXT GW xPTS</ColumnHeading>
            </tr>
          </thead>
          <tbody aria-live="polite">
            {loading && <TableMessage>Loading player forecasts…</TableMessage>}
            {!loading && error && (
              <tr>
                <td colSpan={4} className="h-36 px-6 text-center">
                  <p role="alert" className="text-sm text-[var(--fl-negative)]">{error}</p>
                  <button
                    type="button"
                    onClick={onRetry}
                    className="mt-3 rounded-md border border-[var(--fl-border)] px-3 py-2 text-xs font-medium text-[var(--fl-text)] hover:bg-[var(--fl-surface-2)]"
                  >
                    Try again
                  </button>
                </td>
              </tr>
            )}
            {!loading && !error && predictions.map((player) => (
              <PredictionRow
                key={`${player.id}-${player.gameweek}`}
                player={player}
                playerIds={playerIds}
              />
            ))}
            {!loading && !error && predictions.length === 0 && (
              <EmptyMessage blankGameweek={blankGameweek} hasPredictions={hasPredictions} />
            )}
          </tbody>
        </table>
      </div>

      {!loading && !error && totalPages > 1 && (
        <nav
          aria-label="Player forecast pagination"
          className="flex flex-wrap items-center justify-between gap-3 border-t border-[var(--fl-border)] px-5 py-3 text-xs text-[var(--fl-secondary)] sm:px-6"
        >
          <span>
            Page <strong className="text-[var(--fl-text)]">{page}</strong> of{' '}
            <strong className="text-[var(--fl-text)]">{totalPages}</strong> ({totalCount} players)
          </span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={page <= 1}
              onClick={() => onPageChange(page - 1)}
              className="rounded-md border border-[var(--fl-border)] bg-[var(--fl-surface)] px-3 py-1.5 font-medium text-[var(--fl-text)] hover:bg-[var(--fl-surface-2)] disabled:cursor-not-allowed disabled:opacity-45"
            >
              Previous
            </button>
            <button
              type="button"
              disabled={page >= totalPages}
              onClick={() => onPageChange(page + 1)}
              className="rounded-md border border-[var(--fl-border)] bg-[var(--fl-surface)] px-3 py-1.5 font-medium text-[var(--fl-text)] hover:bg-[var(--fl-surface-2)] disabled:cursor-not-allowed disabled:opacity-45"
            >
              Next
            </button>
          </div>
        </nav>
      )}
    </div>
  )
}

function ColumnHeading({ children }: { children: string }) {
  return <th scope="col" className="px-4 py-3 font-medium tracking-wide first:pl-6">{children}</th>
}

function formatUpcomingFixture(player: PlayerPrediction): string {
  const teamName = player.clubName || player.club
  const opp = player.opponent?.trim()
  if (opp && opp !== '—') {
    const venue = player.homeAway ? ` (${player.homeAway})` : ''
    return `${teamName} vs ${opp}${venue}`
  }
  if (player.fixture && player.fixture !== '—') {
    return `${teamName} · ${player.fixture}`
  }
  return teamName
}

function PredictionRow({ player, playerIds }: { player: PlayerPrediction; playerIds: string[] }) {
  const nextXpts = player.nextExpectedPoints ?? player.expectedPoints
  const teamName = player.clubName || player.club

  return (
    <tr className="border-t border-[var(--fl-border)] text-[var(--fl-secondary)]">
      <td className="px-6 py-4">
        <Link
          to={`/player-analysis/${encodeURIComponent(player.id)}/${player.gameweek}`}
          state={{ playerIds }}
          className="font-semibold text-[var(--fl-text)] underline-offset-2 hover:text-[var(--fl-accent)] hover:underline"
          aria-label={`Open player analysis for ${player.name}`}
        >{player.name}</Link>
        <div className="mt-1 text-xs text-[var(--fl-secondary)]">{teamName}</div>
      </td>
      <td className="px-4 py-4"><PositionBadge position={player.position} /></td>
      <td className="px-4 py-4 text-[var(--fl-text)]">{formatUpcomingFixture(player)}</td>
      <td className="px-4 py-4 font-mono font-semibold text-[var(--fl-accent)]">
        {nextXpts === null ? '—' : formatNumber(nextXpts)}
      </td>
    </tr>
  )
}

function PositionBadge({ position }: { position: PlayerPrediction['position'] }) {
  const colors = {
    GK: 'position-gk',
    DEF: 'position-def',
    MID: 'position-mid',
    FWD: 'position-fwd',
  }

  return <span className={`inline-flex min-w-10 justify-center rounded px-2 py-1 text-[10px] font-medium ${colors[position]}`}>{position}</span>
}

function EmptyMessage({ blankGameweek, hasPredictions }: { blankGameweek: boolean; hasPredictions: boolean }) {
  let message = 'No player forecasts are available yet.'
  if (blankGameweek) message = 'No fixtures are scheduled for this gameweek.'
  else if (hasPredictions) message = 'No players match those filters.'
  return <TableMessage>{message}</TableMessage>
}

function TableMessage({ children }: { children: string }) {
  return <tr><td colSpan={4} className="h-36 px-6 text-center text-sm text-[var(--fl-secondary)]">{children}</td></tr>
}

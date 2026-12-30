import type { PlayerPrediction } from '../../types/predictions'
import { formatNumber } from '../../utils/numberFormat'
import { Link } from 'react-router-dom'

type PredictionTableProps = {
  predictions: PlayerPrediction[]
  loading: boolean
  error: string
  blankGameweek: boolean
  hasPredictions: boolean
  onRetry: () => void
}

export default function PredictionTable({
  predictions,
  loading,
  error,
  blankGameweek,
  hasPredictions,
  onRetry,
}: PredictionTableProps) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[680px] border-collapse text-left text-sm">
        <thead className="bg-[var(--fl-surface-2)] text-xs text-[var(--fl-secondary)]">
          <tr>
            <ColumnHeading>PLAYER</ColumnHeading>
            <ColumnHeading>POSITION</ColumnHeading>
            <ColumnHeading>FIXTURE</ColumnHeading>
            <ColumnHeading>EXPECTED POINTS</ColumnHeading>
            <ColumnHeading>80% RANGE</ColumnHeading>
          </tr>
        </thead>
        <tbody aria-live="polite">
          {loading && <TableMessage>Loading back-test results…</TableMessage>}
          {!loading && error && (
            <tr>
              <td colSpan={5} className="h-36 px-6 text-center">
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
          {!loading && !error && predictions.map((player) => <PredictionRow key={`${player.id}-${player.gameweek}`} player={player} />)}
          {!loading && !error && predictions.length === 0 && (
            <EmptyMessage blankGameweek={blankGameweek} hasPredictions={hasPredictions} />
          )}
        </tbody>
      </table>
    </div>
  )
}

function ColumnHeading({ children }: { children: string }) {
  return <th scope="col" className="px-4 py-3 font-medium tracking-wide first:pl-6">{children}</th>
}

function PredictionRow({ player }: { player: PlayerPrediction }) {
  const range = player.lowerBound === null || player.upperBound === null
    ? '—'
    : `${formatNumber(player.lowerBound)} – ${formatNumber(player.upperBound)}`

  return (
    <tr className="border-t border-[var(--fl-border)] text-[var(--fl-secondary)]">
      <td className="px-6 py-4">
        <Link
          to={`/player-analysis/${encodeURIComponent(player.id)}/${player.gameweek}`}
          className="font-semibold text-[var(--fl-text)] underline-offset-2 hover:text-[var(--fl-accent)] hover:underline"
          aria-label={`Open back-test details for ${player.name}`}
        >{player.name}</Link>
        <div className="mt-1 text-xs text-[var(--fl-secondary)]">{player.club}</div>
      </td>
      <td className="px-4 py-4"><PositionBadge position={player.position} /></td>
      <td className="px-4 py-4">{player.fixture}</td>
      <td className="px-4 py-4 font-mono font-semibold text-[var(--fl-accent)]">
        {player.expectedPoints === null ? '—' : formatNumber(player.expectedPoints)}
      </td>
      <td className="px-4 py-4 font-mono">
        {range}<span className="ml-1 font-sans text-xs text-[var(--fl-secondary)]">pts</span>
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
  let message = 'No back-test results are available yet.'
  if (blankGameweek) message = 'No results for this gameweek.'
  else if (hasPredictions) message = 'No players match those filters.'
  return <TableMessage>{message}</TableMessage>
}

function TableMessage({ children }: { children: string }) {
  return <tr><td colSpan={5} className="h-36 px-6 text-center text-sm text-[var(--fl-secondary)]">{children}</td></tr>
}

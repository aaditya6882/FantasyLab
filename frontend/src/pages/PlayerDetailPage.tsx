import { useEffect, useState } from 'react'
import { ArrowLeft } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'
import { getPlayerPredictions } from '../api/predictions'
import type { PlayerPrediction } from '../types/predictions'
import { formatNumber } from '../utils/numberFormat'

export default function PlayerDetailPage() {
  const { playerCode, round } = useParams()
  const [player, setPlayer] = useState<PlayerPrediction | null>(null)
  const [season, setSeason] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let current = true
    getPlayerPredictions()
      .then((data) => {
        if (!current) return
        setSeason(data.season)
        setPlayer(data.predictions.find((item) => item.id === playerCode && item.gameweek === Number(round)) ?? null)
      })
      .catch(() => {
        if (current) setError('Player details could not be loaded.')
      })
      .finally(() => {
        if (current) setLoading(false)
      })

    return () => { current = false }
  }, [playerCode, round])

  if (loading) {
    return <div className="rounded-lg border border-[var(--fl-border)] bg-[var(--fl-surface)] p-6 text-sm text-[var(--fl-secondary)]" aria-busy="true">Loading player details…</div>
  }

  if (error || !player) {
    return (
      <section className="rounded-xl border border-[var(--fl-border)] bg-[var(--fl-surface)] p-6">
        <p className="text-xs font-semibold uppercase tracking-[0.12em] text-[var(--fl-secondary)]">02 / PLAYER INTELLIGENCE</p>
        <h1 className="mt-2 text-3xl text-[var(--fl-text)]">Player Analysis</h1>
        <p className="mt-2 text-sm text-[var(--fl-secondary)]">{error || 'No result was found for this player and gameweek.'}</p>
        <BackToResults />
      </section>
    )
  }

  const hasRange = player.lowerBound !== null && player.upperBound !== null
  const rangeWidth = hasRange
    ? Math.max(1, (player.upperBound ?? 0) - (player.lowerBound ?? 0))
    : 1
  const expectedOffset = player.lowerBound !== null && player.upperBound !== null && player.expectedPoints !== null
    ? Math.max(0, Math.min(100, ((player.expectedPoints - player.lowerBound) / rangeWidth) * 100))
    : 50

  return (
    <div className="mx-auto max-w-6xl space-y-4 pb-8 pt-3 sm:space-y-4 sm:pt-4">
      <header className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.12em] text-[var(--fl-secondary)]">02 / PLAYER INTELLIGENCE</p>
          <h1 className="mt-2 text-3xl text-[var(--fl-text)] sm:text-4xl">Player Analysis</h1>
          <p className="mt-2 text-sm text-[var(--fl-secondary)]">Back-test result for {player.name} in gameweek {player.gameweek}.</p>
        </div>
        <Link
          to="/player-analysis"
          className="inline-flex min-h-10 items-center justify-center gap-2 self-start rounded-md bg-[var(--fl-accent)] px-4 text-sm font-medium text-white no-underline hover:opacity-90 sm:self-auto"
        >
          <ArrowLeft aria-hidden="true" className="size-4" /> Back to results
        </Link>
      </header>

      <section className="flex flex-col justify-between gap-4 rounded-xl border border-[var(--fl-border)] bg-[var(--fl-surface)] p-4 sm:flex-row sm:items-center sm:px-5 sm:py-4" aria-label="Player summary">
        <div className="flex min-w-0 items-center gap-4">
          <PositionBadge position={player.position} />
          <div className="min-w-0">
            <h2 className="truncate text-2xl text-[var(--fl-text)]">{player.name}</h2>
            <p className="mt-1 text-sm text-[var(--fl-secondary)]">{season} <span aria-hidden="true">/</span> {player.position} <span aria-hidden="true">/</span> Gameweek {player.gameweek}</p>
          </div>
        </div>
        <div className="flex flex-wrap gap-2 sm:justify-end">
          <span className="rounded bg-[var(--fl-surface-2)] px-2.5 py-1.5 text-xs font-medium text-[var(--fl-text)]">Gameweek {player.gameweek}</span>
          <span className="rounded bg-[var(--fl-nav-active)] px-2.5 py-1.5 text-xs font-medium text-[var(--fl-accent)]">{player.fixtures === null ? 'Fixture count unavailable' : `${player.fixtures} ${player.fixtures === 1 ? 'fixture' : 'fixtures'}`}</span>
        </div>
      </section>

      <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4" aria-label="Prediction summary">
        <MetricCard label="EXPECTED POINTS" value={player.expectedPoints === null ? '—' : formatNumber(player.expectedPoints)} detail={`Gameweek ${player.gameweek}`} tone="green" />
        <MetricCard label="LOWER BOUND" value={player.lowerBound === null ? '—' : formatNumber(player.lowerBound)} detail="10th percentile" tone="orange" />
        <MetricCard label="UPPER BOUND" value={player.upperBound === null ? '—' : formatNumber(player.upperBound)} detail="90th percentile" tone="teal" />
        <MetricCard label="FIXTURES" value={player.fixtures === null ? '—' : String(player.fixtures)} detail="In this gameweek" tone="orange" />
      </section>

      <section className="grid gap-4 lg:grid-cols-12">
        <article className="rounded-xl border border-[var(--fl-border)] bg-[var(--fl-surface)] p-5 sm:p-6 lg:col-span-7">
          <h2 className="text-xl text-[var(--fl-text)]">Expected points range</h2>
          <p className="mt-1 text-sm text-[var(--fl-secondary)]">10th to 90th percentile · 80% range</p>
          <div className="mt-8 px-1">
            <div
              className="relative h-3 rounded-full bg-[var(--fl-surface-2)]"
              role="img"
              aria-label={hasRange ? `80% range from ${player.lowerBound} to ${player.upperBound} points` : '80% range unavailable'}
            >
              {hasRange && <span className="absolute inset-0 rounded-full bg-[var(--fl-accent)] opacity-55" />}
              {hasRange && player.expectedPoints !== null && (
                <span className="absolute top-1/2 size-5 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-[var(--fl-surface)] bg-[var(--fl-accent)] shadow-sm" style={{ left: `${expectedOffset}%` }} />
              )}
            </div>
            <div className="mt-4 flex justify-between gap-3 text-sm tabular-nums text-[var(--fl-secondary)]">
              <span>{player.lowerBound === null ? '—' : formatNumber(player.lowerBound)}</span>
              <span className="font-medium text-[var(--fl-text)]">{player.expectedPoints === null ? 'Expected unavailable' : `${formatNumber(player.expectedPoints)} expected`}</span>
              <span>{player.upperBound === null ? '—' : formatNumber(player.upperBound)}</span>
            </div>
          </div>
        </article>

        <article className="rounded-xl border border-[var(--fl-border)] bg-[var(--fl-surface)] p-5 sm:p-6 lg:col-span-5">
          <h2 className="text-xl text-[var(--fl-text)]">Details</h2>
          
          <dl className="mt-4 divide-y divide-[var(--fl-border)] border-y border-[var(--fl-border)]">
            <DetailRow label="Season" value={season} />
            <DetailRow label="Position" value={player.position} />
            <DetailRow label="Fixtures" value={player.fixtures === null ? '—' : String(player.fixtures)} />
          </dl>
        </article>
      </section>
    </div>
  )
}

function MetricCard({ label, value, detail, tone }: { label: string; value: string; detail: string; tone: 'green' | 'orange' | 'teal' }) {
  const valueColor = { green: 'text-[var(--fl-positive)]', orange: 'text-[var(--fl-warning)]', teal: 'text-[var(--fl-teal)]' }[tone]
  const detailColor = { green: 'text-[var(--fl-positive)]', orange: 'text-[var(--fl-warning)]', teal: 'text-[var(--fl-teal)]' }[tone]
  return (
    <article className="min-h-28 rounded-xl border border-[var(--fl-border)] bg-[var(--fl-surface)] p-4">
      <p className="text-xs font-semibold text-[var(--fl-secondary)]">{label}</p>
      <p className={`mt-2 text-3xl font-semibold tabular-nums ${valueColor}`}>{value}</p>
      <p className={`mt-1 text-xs ${detailColor}`}>{detail}</p>
    </article>
  )
}

function DetailRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between gap-4 py-3 text-sm">
      <dt className="text-[var(--fl-secondary)]">{label}</dt>
      <dd className="m-0 text-right font-medium tabular-nums text-[var(--fl-text)]">{value}</dd>
    </div>
  )
}

function PositionBadge({ position }: { position: PlayerPrediction['position'] }) {
  const positionClass = { GK: 'position-gk', DEF: 'position-def', MID: 'position-mid', FWD: 'position-fwd' }[position]
  return <span className={`grid size-12 shrink-0 place-items-center rounded-md text-sm font-semibold ${positionClass}`}>{position}</span>
}

function BackToResults() {
  return <Link to="/player-analysis" className="mt-4 inline-flex text-sm font-medium text-[var(--fl-accent)] hover:underline">Back to results</Link>
}

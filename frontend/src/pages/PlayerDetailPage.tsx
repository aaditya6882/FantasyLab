import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { getPlayerAnalysis } from '../api/predictions'
import type { PlayerAnalysis, PlayerPrediction, Position } from '../types/predictions'
import { formatNumber } from '../utils/numberFormat'

export default function PlayerDetailPage() {
  const { playerCode, round } = useParams()
  const [analysis, setAnalysis] = useState<PlayerAnalysis | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [watchlisted, setWatchlisted] = useState(false)

  useEffect(() => {
    let current = true
    if (!playerCode || !round) return

    setLoading(true)
    setError('')
    getPlayerAnalysis(playerCode, Number(round))
      .then((data) => {
        if (current) setAnalysis(data)
      })
      .catch(() => {
        if (current) setError('Player analysis could not be loaded.')
      })
      .finally(() => {
        if (current) setLoading(false)
      })

    return () => { current = false }
  }, [playerCode, round])

  if (loading) {
    return <div className="mx-auto max-w-6xl rounded-xl border border-[var(--fl-border)] bg-[var(--fl-surface)] p-6 text-sm text-[var(--fl-secondary)]" aria-busy="true">Loading player analysis…</div>
  }
  if (error || !analysis) {
    return (
      <section className="mx-auto max-w-6xl rounded-xl border border-[var(--fl-border)] bg-[var(--fl-surface)] p-6">
        <h1 className="text-3xl text-[var(--fl-text)]">Player Analysis</h1>
        <p className="mt-2 text-sm text-[var(--fl-secondary)]">{error || 'No forecast was found for this player.'}</p>
      </section>
    )
  }

  const { player, recentPoints, upcoming, blankGameweeks } = analysis
  const playerPosition = player.position as Position
  const expectedStarter = analysis.expectedStarter === true
  const predictedPoints = player.expectedPoints === null ? '—' : formatNumber(player.expectedPoints)

  return (
    <div className="mx-auto max-w-6xl space-y-4 pb-8 pt-1 text-[var(--fl-text)] sm:space-y-4">
      <header className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-3xl font-semibold tracking-tight text-[var(--fl-text)] sm:text-[40px]">Player Analysis</h1>
          <p className="mt-1 text-sm text-[var(--fl-secondary)]">Review {player.name}’s form, underlying numbers and upcoming projections.</p>
        </div>
        <div className="flex items-center gap-2">
          <Link
            to="/player-analysis"
            className="inline-flex min-h-9 items-center justify-center rounded-md border border-[var(--fl-border)] bg-[var(--fl-surface)] px-3.5 text-xs font-medium text-[var(--fl-text)] no-underline transition-colors hover:bg-[var(--fl-surface-2)]"
          >
            ← Back
          </Link>
          <button
            type="button"
            aria-pressed={watchlisted}
            onClick={() => setWatchlisted((value) => !value)}
            className="inline-flex min-h-9 items-center justify-center rounded-md bg-[var(--fl-accent)] px-3.5 text-xs font-semibold text-[var(--fl-accent-contrast)] transition-colors hover:brightness-95"
          >{watchlisted ? 'Added to watchlist' : 'Add to watchlist'}</button>
        </div>
      </header>

      <section className="flex min-h-24 flex-col justify-between gap-4 rounded-xl border border-[var(--fl-border)] bg-[var(--fl-surface)] p-4 sm:flex-row sm:items-center sm:px-5" aria-label="Player profile">
        <div className="flex min-w-0 items-center gap-4">
          <span className="grid size-12 shrink-0 place-items-center rounded-lg bg-[var(--fl-negative)]/10 text-sm font-bold text-[var(--fl-negative)]">{player.club}</span>
          <div className="min-w-0">
            <h2 className="truncate text-2xl font-semibold tracking-tight text-[var(--fl-text)]">{player.name}</h2>
            <p className="mt-0.5 text-xs text-[var(--fl-secondary)]">{player.clubName} <span className="px-1">/</span> {positionName(playerPosition)}{analysis.shirtNumber === null ? '' : ` / #${analysis.shirtNumber}`}</p>
          </div>
        </div>
        <div className="flex flex-wrap gap-2 sm:justify-end">
          {analysis.price !== null && <span className="rounded-md bg-[var(--fl-surface-2)] px-2.5 py-1.5 text-[10px] font-semibold">£{formatNumber(analysis.price)}m</span>}
          <span className="rounded-md bg-[var(--fl-nav-active)] px-2.5 py-1.5 text-[10px] font-semibold text-[var(--fl-positive)]">{expectedStarter ? 'Expected starter' : 'Lineup uncertain'}</span>
        </div>
      </section>

      <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4" aria-label="Player forecast summary">
        <MetricCard label="FORM · LAST 5" value={analysis.formLast5Average === null ? '—' : formatNumber(analysis.formLast5Average)} detail={analysis.formLast5Total === null ? 'Fantasy points unavailable' : `${formatNumber(analysis.formLast5Total)} fantasy points`} tone="green" />
        <MetricCard label="xG / 90" value={formatNullable(analysis.xgPer90)} detail="Last five appearances" tone="orange" />
        <MetricCard label="xA / 90" value={formatNullable(analysis.xaPer90)} detail="Last five appearances" tone="teal" />
        <MetricCard label={`GW${player.gameweek} xPTS`} value={predictedPoints} detail={`${player.opponent}${analysis.expectedMinutes === null ? '' : ` · ${analysis.expectedMinutes} expected min`}`} tone="orange" />
      </section>

      <section className="grid gap-4 lg:grid-cols-12">
        <article className="rounded-xl border border-[var(--fl-border)] bg-[var(--fl-surface)] p-4 sm:p-5 lg:col-span-7" aria-labelledby="recent-points-title">
          <h2 id="recent-points-title" className="text-xl font-semibold tracking-tight">Recent points</h2>
          <p className="mt-1 text-xs text-[var(--fl-secondary)]">Last five appearances, including bonus</p>
          <RecentPointsChart points={recentPoints} />
        </article>

        <article className="rounded-xl border border-[var(--fl-border)] bg-[var(--fl-surface)] p-4 sm:p-5 lg:col-span-5" aria-labelledby="upcoming-title">
          <h2 id="upcoming-title" className="text-xl font-semibold tracking-tight">Next four fixtures</h2>
          <p className="mt-1 text-xs text-[var(--fl-secondary)]">Per-game expected fantasy points</p>
          <div className="mt-3 overflow-x-auto">
            <table className="w-full min-w-[360px] border-collapse text-xs">
              <thead className="bg-[var(--fl-surface-2)] text-[10px] text-[var(--fl-secondary)]">
                <tr><th className="rounded-l px-2.5 py-2 text-left font-medium">Gameweek</th><th className="px-2 py-2 text-left font-medium">Opponent</th><th className="rounded-r px-2.5 py-2 text-right font-medium">xPts</th></tr>
              </thead>
              <tbody>
                {upcoming.map((fixture) => <FixtureRow key={fixture.gameweek} fixture={fixture} />)}
                {upcoming.length === 0 && <tr><td colSpan={3} className="py-5 text-center text-[var(--fl-secondary)]">No upcoming fixtures available.</td></tr>}
              </tbody>
            </table>
          </div>
          <p className="mt-2 text-[10px] text-[var(--fl-secondary)]">{blankGameweeks.length > 0 ? `${player.clubName} blanked in ${blankGameweeks.map((week) => `GW${week}`).join(', ')}.` : 'Forecasts follow the next scheduled fixtures.'}</p>
        </article>
      </section>

      <section className="rounded-xl border border-[var(--fl-border)] bg-[var(--fl-surface)] p-4 sm:p-5" aria-labelledby="underlying-title">
        <h2 id="underlying-title" className="text-xl font-semibold tracking-tight">Underlying numbers</h2>
        <p className="mt-1 text-xs text-[var(--fl-secondary)]">Last five appearances · measured vs expected</p>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full min-w-[500px] border-collapse text-xs">
            <thead className="bg-[var(--fl-surface-2)] text-[10px] text-[var(--fl-secondary)]">
              <tr><th className="rounded-l px-2.5 py-2 text-left font-medium">Metric</th><th className="px-2.5 py-2 text-right font-medium">Total</th><th className="rounded-r px-2.5 py-2 text-right font-medium">Per 90</th></tr>
            </thead>
            <tbody>
              <UnderlyingRow label="Minutes played" total={formatNullable(analysis.minutesLast5)} per90={formatNullable(analysis.expectedMinutes)} />
              <UnderlyingRow label="Goals / expected goals" total={pair(analysis.goalsLast5, analysis.expectedGoalsLast5)} per90={pair(per90(analysis.goalsLast5, analysis.minutesLast5), analysis.xgPer90)} />
              <UnderlyingRow label="Assists / expected assists" total={pair(analysis.assistsLast5, analysis.expectedAssistsLast5)} per90={pair(per90(analysis.assistsLast5, analysis.minutesLast5), analysis.xaPer90)} />
              <UnderlyingRow label="Fantasy points" total={formatNullable(analysis.formLast5Total)} per90={analysis.formLast5Average === null ? '—' : formatNumber(analysis.formLast5Average)} />
            </tbody>
          </table>
        </div>
      </section>

      <footer className="flex flex-wrap justify-between gap-2 pt-1 text-[9px] font-semibold uppercase tracking-[0.08em] text-[var(--fl-secondary)]">
        <span>FantasyLab / {analysis.season} season</span>
        <span>Projections are estimates, not guarantees.</span>
      </footer>
    </div>
  )
}

function RecentPointsChart({ points }: { points: PlayerAnalysis['recentPoints'] }) {
  if (points.length === 0) return <div className="mt-4 grid h-48 place-items-center text-xs text-[var(--fl-secondary)]">Recent appearance data is unavailable.</div>
  const width = 620
  const height = 210
  const left = 34
  const right = 610
  const top = 18
  const bottom = 172
  const maximum = Math.max(20, Math.ceil(Math.max(...points.map((point) => point.points)) / 5) * 5)
  const plotWidth = right - left
  const slot = plotWidth / points.length
  const barWidth = Math.min(60, slot * 0.54)
  const y = (value: number) => bottom - (value / maximum) * (bottom - top)

  return (
    <svg className="mt-3 h-[210px] w-full overflow-visible" viewBox={`0 0 ${width} ${height}`} role="img" aria-label={`Fantasy points in the last ${points.length} appearances`}>
      {[0, 5, 10, 15, 20].filter((value) => value <= maximum).map((value) => (
        <g key={value}>
          <line x1={left} x2={right} y1={y(value)} y2={y(value)} stroke="var(--fl-border)" strokeWidth="1" />
          <text x="4" y={y(value) + 4} fill="var(--fl-secondary)" fontSize="10">{value}</text>
        </g>
      ))}
      {points.map((point, index) => {
        const x = left + slot * index + (slot - barWidth) / 2
        const barY = y(Math.max(0, point.points))
        return (
          <g key={`${point.gameweek}-${index}`}>
            <rect x={x} y={barY} width={barWidth} height={Math.max(0, bottom - barY)} rx="3" fill={index === points.length - 1 ? 'var(--fl-positive)' : 'var(--fl-secondary)'} opacity={index === points.length - 1 ? 0.92 : 0.55} />
            <text x={x + barWidth / 2} y={bottom + 20} textAnchor="middle" fill="var(--fl-secondary)" fontSize="10">GW{point.gameweek}</text>
          </g>
        )
      })}
    </svg>
  )
}

function FixtureRow({ fixture }: { fixture: PlayerPrediction }) {
  return (
    <tr className="border-b border-[var(--fl-border)] last:border-0">
      <td className="px-2.5 py-2.5 font-semibold text-[var(--fl-text)]">GW{fixture.gameweek}</td>
      <td className="px-2 py-2.5 text-[var(--fl-secondary)]">{fixture.opponent}</td>
      <td className="px-2.5 py-2.5 text-right font-medium tabular-nums text-[var(--fl-warning)]">{formatNullable(fixture.expectedPoints)}</td>
    </tr>
  )
}

function MetricCard({ label, value, detail, tone }: { label: string; value: string; detail: string; tone: 'green' | 'orange' | 'teal' }) {
  const valueColor = { green: 'text-[var(--fl-positive)]', orange: 'text-[var(--fl-warning)]', teal: 'text-[var(--fl-teal)]' }[tone]
  const detailColor = { green: 'text-[var(--fl-positive)]', orange: 'text-[var(--fl-warning)]', teal: 'text-[var(--fl-teal)]' }[tone]
  return (
    <article className="min-h-[124px] rounded-xl border border-[var(--fl-border)] bg-[var(--fl-surface)] p-4">
      <p className="text-[10px] font-semibold text-[var(--fl-secondary)]">{label}</p>
      <p className={`mt-2 text-[34px] font-semibold leading-none tracking-tight tabular-nums ${valueColor}`}>{value}</p>
      <p className={`mt-2 text-[10px] ${detailColor}`}>{detail}</p>
    </article>
  )
}

function UnderlyingRow({ label, total, per90 }: { label: string; total: string; per90: string }) {
  return (
    <tr className="border-b border-[var(--fl-border)] last:border-0">
      <th scope="row" className="px-2.5 py-2.5 text-left font-medium text-[var(--fl-text)]">{label}</th>
      <td className="px-2.5 py-2.5 text-right tabular-nums text-[var(--fl-text)]">{total}</td>
      <td className="px-2.5 py-2.5 text-right tabular-nums text-[var(--fl-text)]">{per90}</td>
    </tr>
  )
}

function positionName(position: Position) {
  return { GK: 'Goalkeeper', DEF: 'Defender', MID: 'Midfielder', FWD: 'Forward' }[position]
}

function formatNullable(value: number | null) {
  return value === null ? '—' : formatNumber(value)
}

function pair(actual: number | null, expected: number | null) {
  return actual === null && expected === null ? '—' : `${formatNullable(actual)} / ${expected === null ? '—' : formatNumber(expected)}`
}

function per90(total: number | null, minutes: number | null) {
  return total === null || minutes === null || minutes <= 0 ? null : total / minutes * 90
}

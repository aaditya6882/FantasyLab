import type { PlayerPrediction, PositionFilter } from '../../types/predictions'
import { formatNumber } from '../../utils/numberFormat'

type PredictionSummaryProps = {
  count: number
  topPlayer?: PlayerPrediction
  averagePoints: number | null
  averageRange: number | null
  loading: boolean
  position: PositionFilter
}

export default function PredictionSummary({
  count,
  topPlayer,
  averagePoints,
  averageRange,
  loading,
  position,
}: PredictionSummaryProps) {
  const positionNames = { GK: 'goalkeepers', DEF: 'defenders', MID: 'midfielders', FWD: 'forwards' }
  const positionCaption = position === 'ALL' ? 'Across all positions' : `Across ${positionNames[position]}`

  return (
    <section aria-label="Prediction summary" className="mb-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
      <SummaryCard label="PLAYERS IN VIEW" value={loading ? '…' : String(count)} detail="Selected filters" />
      <SummaryCard
        label="HIGHEST PREDICTION"
        value={loading ? '…' : topPlayer?.expectedPoints == null ? '—' : `${formatNumber(topPlayer.expectedPoints)} pts`}
        detail={loading ? 'Loading results' : topPlayer?.name ?? 'No players to show'}
        featured
      />
      <SummaryCard
        label="AVERAGE PREDICTION"
        value={loading ? '…' : averagePoints === null ? '—' : `${formatNumber(averagePoints)} pts`}
        detail={positionCaption}
      />
      <SummaryCard
        label="AVERAGE 80% RANGE"
        value={loading ? '…' : averageRange === null ? '—' : `${formatNumber(averageRange)} pts`}
        detail="Distance between lower and upper bounds"
      />
    </section>
  )
}

function SummaryCard({
  label,
  value,
  detail,
  featured = false,
}: {
  label: string
  value: string
  detail: string
  featured?: boolean
}) {
  const style = featured ? 'border-[var(--fl-border)] bg-[var(--fl-surface-2)]' : 'border-[var(--fl-border)] bg-[var(--fl-surface)]'

  return (
    <article className={`min-h-28 rounded-xl border p-4 ${style}`}>
      <p className="text-xs font-semibold text-[var(--fl-secondary)]">{label}</p>
      <p className="mt-2 text-3xl font-semibold text-[var(--fl-accent)]">{value}</p>
      <p className="mt-2 truncate text-xs text-[var(--fl-secondary)]">{detail}</p>
    </article>
  )
}

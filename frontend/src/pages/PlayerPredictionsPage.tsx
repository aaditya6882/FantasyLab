import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import PredictionSummary from '../components/predictions/PredictionSummary'
import PredictionFilters from '../components/predictions/PredictionFilters'
import PredictionTable from '../components/predictions/PredictionTable'
import { getPlayerPredictions } from '../api/predictions'
import type { PlayerPrediction, PositionFilter } from '../types/predictions'

const PAGE_SIZE = 20

type PlayerPredictionsPageProps = {
  gameweek: number
  onGameweekChange: (gameweek: number) => void
  onGameweeksChange: (gameweeks: number[]) => void
  onCurrentGameweekChange?: (currentGameweek: number) => void
}

export default function PlayerPredictionsPage({
  gameweek,
  onGameweekChange,
  onGameweeksChange,
  onCurrentGameweekChange,
}: PlayerPredictionsPageProps) {
  const [predictions, setPredictions] = useState<PlayerPrediction[]>([])
  const [gameweeks, setGameweeks] = useState<number[]>([])
  const [season, setSeason] = useState('')
  const [position, setPosition] = useState<PositionFilter>('ALL')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const searchInputRef = useRef<HTMLInputElement>(null)
  const selectedGameweekRef = useRef(gameweek)
  selectedGameweekRef.current = gameweek

  const loadPredictions = useCallback(async () => {
    setLoading(true)
    setError('')

    try {
      const data = await getPlayerPredictions()
      setPredictions(data.predictions)
      setGameweeks(data.gameweeks)
      onGameweeksChange(data.gameweeks)
      const nextGameweek = data.gameweeks.length > 0 ? Math.min(...data.gameweeks) : null
      if (data.currentGameweek) {
        onCurrentGameweekChange?.(data.currentGameweek)
      } else if (nextGameweek !== null) {
        onCurrentGameweekChange?.(Math.max(1, nextGameweek - 1))
      }
      if (nextGameweek !== null && (selectedGameweekRef.current === 0 || !data.gameweeks.includes(selectedGameweekRef.current))) {
        onGameweekChange(nextGameweek)
      }
      setSeason(data.season)
    } catch {
      setError('Player predictions could not be loaded.')
    } finally {
      setLoading(false)
    }
  }, [onCurrentGameweekChange, onGameweekChange, onGameweeksChange])

  useEffect(() => {
    void loadPredictions()
  }, [loadPredictions])

  useEffect(() => {
    function focusSearch(event: KeyboardEvent) {
      const target = event.target
      const isEditing = target instanceof HTMLElement && (
        target.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName)
      )
      if (event.key === '/' && !isEditing && !event.altKey && !event.ctrlKey && !event.metaKey) {
        event.preventDefault()
        searchInputRef.current?.focus()
      }
    }

    window.addEventListener('keydown', focusSearch)
    return () => window.removeEventListener('keydown', focusSearch)
  }, [])

  const nextGwPointsByPlayer = useMemo(() => {
    const map = new Map<string, number | null>()
    for (const p of predictions) {
      if (p.gameweek === gameweek + 1) {
        map.set(p.id, p.expectedPoints)
      }
    }
    return map
  }, [predictions, gameweek])

  const visiblePredictions = useMemo(() => {
    const searchText = search.trim().toLowerCase()

    return predictions
      .filter((player) => player.gameweek === gameweek)
      .filter((player) => position === 'ALL' || player.position === position)
      .filter((player) => {
        const playerText = `${player.name} ${player.club} ${player.position}`.toLowerCase()
        return playerText.includes(searchText)
      })
      .map((player) => ({
        ...player,
        nextExpectedPoints: nextGwPointsByPlayer.get(player.id) ?? player.expectedPoints,
      }))
      .sort((first, second) => (second.expectedPoints ?? -Infinity) - (first.expectedPoints ?? -Infinity))
  }, [predictions, gameweek, position, search, nextGwPointsByPlayer])

  useEffect(() => {
    setPage(1)
  }, [gameweek, position, search])

  const totalPages = Math.max(1, Math.ceil(visiblePredictions.length / PAGE_SIZE))
  const safePage = Math.min(page, totalPages)
  const paginatedPredictions = useMemo(() => {
    const start = (safePage - 1) * PAGE_SIZE
    return visiblePredictions.slice(start, start + PAGE_SIZE)
  }, [visiblePredictions, safePage])
  const allPlayerIds = useMemo(() => visiblePredictions.map((p) => p.id), [visiblePredictions])

  const topPlayer = visiblePredictions[0]
  const averagePoints = getAveragePoints(visiblePredictions)
  const blankGameweek = gameweeks.length > 0 && !predictions.some((player) => player.gameweek === gameweek)

  return (
    <div className="mx-auto max-w-6xl px-5 pb-10 pt-8 text-[var(--fl-text)] sm:px-8 sm:pt-11">

      <PredictionSummary
        count={visiblePredictions.length}
        topPlayer={topPlayer}
        averagePoints={averagePoints}
        loading={loading}
        position={position}
      />

      <section aria-labelledby="board-title" className="overflow-hidden rounded-xl border border-[var(--fl-border)] bg-[var(--fl-surface)]">
        <PredictionFilters
          search={search}
          position={position}
          searchInputRef={searchInputRef}
          onSearchChange={setSearch}
          onPositionChange={setPosition}
        />

        <PredictionTable
          predictions={paginatedPredictions}
          allPlayerIds={allPlayerIds}
          loading={loading}
          error={error}
          blankGameweek={blankGameweek}
          hasPredictions={predictions.length > 0}
          page={safePage}
          totalPages={totalPages}
          totalCount={visiblePredictions.length}
          onPageChange={setPage}
          onRetry={() => void loadPredictions()}
        />

        <footer className="flex flex-wrap justify-between gap-2 border-t border-[var(--fl-border)] px-5 py-3 text-xs text-[var(--fl-secondary)] sm:px-6">
          <span>Expected points are model forecasts.</span>
          <span>{loading ? 'Loading…' : `${visiblePredictions.length} players`}</span>
        </footer>
      </section>

      <footer className="mt-6 flex justify-between text-[10px] font-medium tracking-[.08em] text-[var(--fl-secondary)]">
        <span>FantasyLab / Player analysis</span>
        <span>{season}</span>
      </footer>
    </div>
  )
}

function getAveragePoints(players: PlayerPrediction[]) {
  const available = players.flatMap((player) => player.expectedPoints === null ? [] : [player.expectedPoints])
  if (available.length === 0) return null

  const total = available.reduce((sum, points) => sum + points, 0)
  return total / available.length
}


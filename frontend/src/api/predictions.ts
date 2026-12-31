import type { PlayerAnalysis, PredictionData } from '../types/predictions'

/** Gameweeks available in a standard Fantasy Premier League season. */
export const MOCK_GAMEWEEKS = Array.from({ length: 38 }, (_, index) => index + 1)

let predictionsCache: PredictionData | null = null
let predictionsInFlight: Promise<PredictionData> | null = null
const analysisCache = new Map<string, PlayerAnalysis>()
const analysisInFlight = new Map<string, Promise<PlayerAnalysis>>()

/** Load the prediction board from the backend API (cached in memory per session). */
export async function getPlayerPredictions(forceRefresh = false): Promise<PredictionData> {
  if (!forceRefresh && predictionsCache) {
    return predictionsCache
  }
  if (!forceRefresh && predictionsInFlight) {
    return predictionsInFlight
  }

  predictionsInFlight = fetch('/api/predictions')
    .then(async (response) => {
      if (!response.ok) {
        throw new Error(`Could not load player predictions (${response.status}).`)
      }
      const data = (await response.json()) as PredictionData
      predictionsCache = data
      return data
    })
    .finally(() => {
      predictionsInFlight = null
    })

  return predictionsInFlight
}

export async function getPlayerAnalysis(
  playerCode: string,
  gameweek: number,
  forceRefresh = false,
): Promise<PlayerAnalysis> {
  const key = `${playerCode}:${gameweek}`
  if (!forceRefresh && analysisCache.has(key)) {
    return analysisCache.get(key)!
  }
  if (!forceRefresh && analysisInFlight.has(key)) {
    return analysisInFlight.get(key)!
  }

  const query = new URLSearchParams({ gameweek: String(gameweek) })
  const request = fetch(`/api/predictions/players/${encodeURIComponent(playerCode)}?${query}`)
    .then(async (response) => {
      if (!response.ok) {
        throw new Error(`Could not load player analysis (${response.status}).`)
      }
      const data = (await response.json()) as PlayerAnalysis
      analysisCache.set(key, data)
      return data
    })
    .finally(() => {
      analysisInFlight.delete(key)
    })

  analysisInFlight.set(key, request)
  return request
}

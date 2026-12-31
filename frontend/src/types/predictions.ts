export type Position = 'GK' | 'DEF' | 'MID' | 'FWD'

export type PositionFilter = 'ALL' | Position
export type GameweekFilter = number

export interface PlayerPrediction {
  id: string
  name: string
  club: string
  clubName: string
  position: Position
  gameweek: number
  fixture: string
  opponent: string
  homeAway: string
  fixtures: number | null
  currentPoints?: number | null
  expectedPoints: number | null
  nextExpectedPoints?: number | null
}

export interface RecentAppearance {
  gameweek: number
  points: number
}

export interface PlayerAnalysis {
  season: string
  player: PlayerPrediction
  shirtNumber: number | null
  price: number | null
  expectedStarter: boolean | null
  formLast5Average: number | null
  formLast5Total: number | null
  xgPer90: number | null
  xaPer90: number | null
  expectedMinutes: number | null
  minutesLast5: number | null
  goalsLast5: number | null
  expectedGoalsLast5: number | null
  assistsLast5: number | null
  expectedAssistsLast5: number | null
  recentPoints: RecentAppearance[]
  upcoming: PlayerPrediction[]
  blankGameweeks: number[]
}

export interface PredictionData {
  season: string
  currentGameweek?: number | null
  gameweeks: number[]
  predictions: PlayerPrediction[]
}

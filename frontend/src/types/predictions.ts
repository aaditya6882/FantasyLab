export type Position = 'GK' | 'DEF' | 'MID' | 'FWD'

export type PositionFilter = 'ALL' | Position
export type GameweekFilter = number

export interface PlayerPrediction {
  id: string
  name: string
  club: string
  position: Position
  gameweek: number
  fixture: string
  fixtures: number | null
  expectedPoints: number | null
  lowerBound: number | null
  upperBound: number | null
}

export interface PredictionData {
  season: string
  gameweeks: number[]
  predictions: PlayerPrediction[]
}

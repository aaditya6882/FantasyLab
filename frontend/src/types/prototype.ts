export type Position = "GK" | "DEF" | "MID" | "FWD";

export interface LandingLockSample {
  gameweek: number;
  unrestrictedXpts: number;
  lockedPlayer: string;
  lockedXpts: number;
  lockCost: number;
  rangeLow: number;
  rangeHigh: number;
  swapOut: string;
  swapIn: string;
  dataLabel: string;
}

export interface AppearancePoint {
  gameweek: number;
  opponent: string;
  points: number;
  minutes: number;
}

export interface UpcomingFixture {
  gameweek: number;
  opponent: string | null;
  venue: "H" | "A" | null;
  xpts: number;
  isBlank: boolean;
}

export interface PlayerStatRow {
  metric: string;
  total: string;
  per90: string;
}

export interface PlayerAnalysisRecord {
  id: string;
  name: string;
  club: string;
  clubCode: string;
  shirtNumber: number;
  positionLabel: string;
  position: Position;
  price: number;
  availability: string;
  gameweek: number;
  xpts: number;
  nextOpponentLabel: string;
  rangeLow: number;
  rangeHigh: number;
  expectedMinutes: number;
  formLast5: number;
  formTotalLast5: number;
  xgPer90: number;
  xaPer90: number;
  lastFiveAppearances: AppearancePoint[];
  nextFourFixtures: UpcomingFixture[];
  blankNote?: string;
  statsTable: PlayerStatRow[];
  dataLabel: string;
}

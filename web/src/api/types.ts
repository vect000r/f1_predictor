export type Phase = 'pre_season' | 'in_season' | 'off_season'
export type SessionKind = 'qualifying' | 'sprint_qualifying' | 'sprint' | 'race'
export type RaceStatus = 'upcoming' | 'in_progress' | 'completed' | 'cancelled'
export type DataSource = 'jolpica' | 'openf1'

export interface DriverRef {
  id: string
  code: string | null
  given_name: string
  family_name: string
}

export interface ConstructorRef {
  id: string
  name: string
}

export interface CircuitRef {
  id: string
  name: string
  locality: string | null
  country: string | null
}

export interface SessionRef {
  kind: SessionKind
  starts_at: string | null
  has_results: boolean
}

export interface Health {
  status: 'ok'
}

export interface ErrorBody {
  detail: unknown
}

export interface NextEvent {
  season: number
  round: number
  race_name: string
  session: SessionKind
  starts_at: string
}

export interface StatusResponse {
  phase: Phase
  season: number | null
  standings_season: number | null
  latest_completed_round: number | null
  next_event: NextEvent | null
  last_sync_at: string | null
  last_sync_status: 'ok' | 'failed' | null
}

export interface SeasonSummary {
  year: number
  rounds: number
  completed_rounds: number
}

export interface SeasonsResponse {
  seasons: SeasonSummary[]
}

export interface RaceSummary {
  round: number
  name: string
  date: string
  circuit: CircuitRef
  has_sprint: boolean
  status: RaceStatus
  sessions: SessionRef[]
}

export interface ScheduleResponse {
  season: number
  races: RaceSummary[]
}

export interface QualifyingRow {
  position: number | null
  driver: DriverRef
  constructor: ConstructorRef
  car_number: number | null
  q1: string | null
  q2: string | null
  q3: string | null
}

export interface ResultRow {
  position: number | null
  position_text: string
  driver: DriverRef
  constructor: ConstructorRef
  car_number: number | null
  grid: number | null
  points: number
  status: string | null
  laps: number | null
  source: DataSource
}

export interface RaceResults {
  qualifying: QualifyingRow[]
  sprint: ResultRow[]
  race: ResultRow[]
}

export interface RaceDetail extends RaceSummary {
  season: number
  results: RaceResults
}

export interface DriverStandingRow {
  position: number | null
  driver: DriverRef
  constructor: ConstructorRef | null
  points: number
  wins: number
}

export interface DriverStandingsResponse {
  season: number
  round: number | null
  standings: DriverStandingRow[]
}

export interface ConstructorStandingRow {
  position: number | null
  constructor: ConstructorRef
  points: number
  wins: number
}

export interface ConstructorStandingsResponse {
  season: number
  round: number | null
  standings: ConstructorStandingRow[]
}

export interface HistoryRound {
  round: number
  race_name: string
}

export interface DriverHistory {
  driver: DriverRef
  points: (number | null)[]
}

export interface StandingsHistoryResponse {
  season: number
  rounds: HistoryRound[]
  drivers: DriverHistory[]
}

export interface DriverListEntry {
  driver: DriverRef
  nationality: string | null
  permanent_number: number | null
  constructor: ConstructorRef | null
  standing: { position: number | null; points: number } | null
}

export interface DriversResponse {
  season: number
  drivers: DriverListEntry[]
}

export interface DriverSeasonResult {
  round: number
  race_name: string
  qualifying_position: number | null
  grid: number | null
  position: number | null
  position_text: string | null
  points: number
  sprint_points: number | null
}

export interface DriverDetail {
  season: number
  driver: DriverRef
  nationality: string | null
  permanent_number: number | null
  constructors: ConstructorRef[]
  standing: { position: number | null; points: number; wins: number } | null
  results: DriverSeasonResult[]
}

export interface RacePredictionEntry {
  predicted_position: number
  driver: DriverRef
  constructor: ConstructorRef | null
  actual_position: number | null
}

export interface RaceBacktest {
  races: number
  mean_abs_position_error: number
  spearman_mean: number | null
  winner_hit_rate: number
  podium_overlap: number
}

export interface RacePredictionResponse {
  season: number | null
  round: number | null
  race_name: string | null
  state: 'upcoming' | 'completed' | 'unavailable'
  unavailable_reason: 'no_races' | 'insufficient_data' | null
  basis: 'qualifying' | 'form' | null
  entries: RacePredictionEntry[]
  backtest: RaceBacktest | null
}

export interface ChampionshipPredictionEntry {
  projected_position: number
  driver: DriverRef
  current_points: number
  projected_points: number
  points_per_race: number
}

export interface ChampionshipBacktest {
  checkpoints: number
  mean_abs_points_error: number
  mean_abs_position_error: number
  champion_hit_rate: number
}

export interface ChampionshipPredictionResponse {
  season: number | null
  state: 'projected' | 'final' | 'unavailable'
  unavailable_reason: 'no_completed_rounds' | 'no_data' | null
  after_round: number | null
  remaining_races: number
  remaining_sprints: number
  entries: ChampionshipPredictionEntry[]
  backtest: ChampionshipBacktest | null
}

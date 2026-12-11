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
  p_win?: number | null
  p_podium?: number | null
  p_points?: number | null
  p_dnf?: number | null
  expected_position?: number | null
  low_data?: boolean | null
}

export interface ModelInfo {
  tag: string
  created_at: string
  data_cutoff_season: number
  data_cutoff_round: number
  objective: string
}

export interface Calibration {
  brier_win: number
  brier_podium: number
  log_loss_win: number
  races: number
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
  basis: 'qualifying' | 'form' | 'model_pre_qualifying' | 'model_post_qualifying' | null
  entries: RacePredictionEntry[]
  backtest: RaceBacktest | null
  model?: ModelInfo | null
  calibration?: Calibration | null
  in_sample?: boolean
}

interface ModelRaceResponse {
  season: number | null
  round: number | null
  race_name: string | null
  state: 'upcoming' | 'completed' | 'unavailable'
  unavailable_reason: 'no_model' | 'no_races' | 'insufficient_data' | null
  model: ModelInfo | null
}

export interface QualifyingEntry {
  predicted_position: number
  driver: DriverRef
  constructor: ConstructorRef
  p_pole: number
  p_top10: number
  expected_position: number
  low_data: boolean
  actual_position: number | null
}

export interface QualifyingPredictionResponse extends ModelRaceResponse {
  entries: QualifyingEntry[]
}

export interface TeammateBattle {
  constructor: ConstructorRef
  drivers: [DriverRef, DriverRef]
  p_a_ahead: number
  quali_p_a_ahead: number
  season_h2h: { a: number; b: number }
}

export interface TeammatesResponse extends ModelRaceResponse {
  teams: TeammateBattle[]
}

export interface ChampionshipPredictionEntry {
  projected_position: number
  driver: DriverRef
  current_points: number
  projected_points: number
  points_per_race: number
  p_title?: number | null
  p_top3?: number | null
  expected_points?: number | null
  points_p10?: number | null
  points_p90?: number | null
}

export interface ConstructorOutlook {
  constructor: ConstructorRef
  current_points: number
  expected_points: number
  p_title: number
  points_p10: number
  points_p90: number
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
  basis?: 'model' | 'v1'
  constructors?: ConstructorOutlook[]
}

export interface DriverTitleOdds {
  driver_id: string
  p_title: number
}

export interface ConstructorTitleOdds {
  constructor_id: string
  p_title: number
}

export interface TitleOddsRound {
  after_round: number
  drivers: DriverTitleOdds[]
  constructors: ConstructorTitleOdds[]
}

export interface ChampionshipHistoryResponse {
  season: number | null
  state: 'available' | 'unavailable'
  unavailable_reason: 'no_model' | 'no_completed_rounds' | 'no_data' | null
  rounds: TitleOddsRound[]
}

export interface PaceStint {
  compound: string
  laps: number
  intercept_ms: number
  slope_ms_per_lap: number
  tyre_age_start: number
  tyre_age_end: number
}

export interface DriverPace {
  driver: DriverRef
  constructor: ConstructorRef | null
  long_run_pace_gap_ms: number | null
  deg_ms_per_lap: number | null
  best_lap_gap_ms: number | null
  stints: PaceStint[]
}

export interface SessionPace {
  type: string
  drivers: DriverPace[]
}

export interface RaceWeather {
  session: string
  rainfall_share: number | null
  track_temp_c: number | null
  air_temp_c: number | null
  wet: boolean
}

export interface RacePaceResponse {
  season: number
  round: number
  sessions: SessionPace[]
  weather: RaceWeather | null
}

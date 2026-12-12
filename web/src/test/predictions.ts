import type {
  ChampionshipPredictionResponse,
  QualifyingPredictionResponse,
  RacePredictionResponse,
  TeammatesResponse,
} from '../api/types'

export const ADA = { id: 'ada', code: 'ADA', given_name: 'Ada', family_name: 'Alder' }
export const BO = { id: 'bo', code: 'BOB', given_name: 'Bo', family_name: 'Birch' }
const TEAM = { id: 'red', name: 'Red Team' }

export const MODEL = {
  tag: 'model-test',
  created_at: '2031-03-05T00:00:00Z',
  data_cutoff_season: 2031,
  data_cutoff_round: 3,
  objective: 'lambdarank',
}

export const MODEL_RACE: RacePredictionResponse = {
  season: 2031,
  round: 4,
  race_name: 'Test Grand Prix',
  state: 'upcoming',
  unavailable_reason: null,
  basis: 'model_pre_qualifying',
  entries: [
    {
      predicted_position: 1,
      driver: ADA,
      constructor: TEAM,
      actual_position: null,
      p_win: 0.34,
      p_podium: 0.7,
      p_points: 0.9,
      p_dnf: 0.08,
      expected_position: 3.2,
      low_data: false,
    },
    {
      predicted_position: 2,
      driver: BO,
      constructor: TEAM,
      actual_position: null,
      p_win: 0.004,
      p_podium: 0.8,
      p_points: 0.85,
      p_dnf: 0.1,
      expected_position: 4.6,
      low_data: true,
    },
  ],
  backtest: null,
  model: MODEL,
  calibration: { brier_win: 0.04, brier_podium: 0.09, log_loss_win: 0.15, races: 40 },
  in_sample: false,
}

const RACE_HEADER = {
  season: 2031,
  round: 4,
  race_name: 'Test Grand Prix',
  state: 'upcoming' as const,
  unavailable_reason: null,
  model: MODEL,
}

export const QUALIFYING: QualifyingPredictionResponse = {
  ...RACE_HEADER,
  entries: [
    {
      predicted_position: 1,
      driver: ADA,
      constructor: TEAM,
      p_pole: 0.55,
      p_top10: 0.99,
      expected_position: 2.1,
      low_data: false,
      actual_position: null,
    },
  ],
}

export const TEAMMATES: TeammatesResponse = {
  ...RACE_HEADER,
  teams: [
    {
      constructor: TEAM,
      drivers: [ADA, BO],
      p_a_ahead: 0.64,
      quali_p_a_ahead: 0.58,
      season_h2h: { a: 7, b: 3 },
    },
  ],
}

export const CONSTRUCTORS = [
  {
    constructor: { id: 'blue', name: 'Blue Team' },
    current_points: 40,
    expected_points: 200,
    p_title: 0.2,
    points_p10: 150,
    points_p90: 250,
  },
  {
    constructor: TEAM,
    current_points: 90,
    expected_points: 400,
    p_title: 0.8,
    points_p10: 350.2,
    points_p90: 449.8,
  },
]

export const MODEL_CHAMPIONSHIP: ChampionshipPredictionResponse = {
  season: 2031,
  state: 'projected',
  unavailable_reason: null,
  after_round: 3,
  remaining_races: 5,
  remaining_sprints: 1,
  entries: [],
  backtest: null,
  basis: 'model',
  constructors: CONSTRUCTORS,
}

import type {
  ConstructorRef,
  DriverPace,
  PaceStint,
  RacePaceResponse,
  SessionPace,
} from '../api/types'

const TEAM: ConstructorRef = { id: 'red', name: 'Red Team' }

type PaceOverrides = Partial<Omit<DriverPace, 'constructor'>> &
  Pick<DriverPace, 'driver'> & { team?: ConstructorRef | null }

export const FAST_DRIVER = { id: 'fast', code: 'FAS', given_name: 'Fay', family_name: 'Fast' }
export const MID_DRIVER = { id: 'mid', code: null, given_name: 'Max', family_name: 'Middle' }
export const SLOW_DRIVER = { id: 'slow', code: 'SLO', given_name: 'Sol', family_name: 'Slow' }
export const IDLE_DRIVER = { id: 'idle', code: 'IDL', given_name: 'Ida', family_name: 'Idle' }

export function stint(overrides: Partial<PaceStint> = {}): PaceStint {
  return {
    compound: 'MEDIUM',
    laps: 8,
    intercept_ms: 90000,
    slope_ms_per_lap: 50,
    tyre_age_start: 2,
    tyre_age_end: 9,
    ...overrides,
  }
}

export function pace({ team = TEAM, ...overrides }: PaceOverrides): DriverPace {
  return {
    constructor: team,
    long_run_pace_gap_ms: 0,
    deg_ms_per_lap: 50,
    best_lap_gap_ms: 0,
    stints: [stint()],
    ...overrides,
  }
}

export const PRACTICE_TWO: SessionPace = {
  type: 'practice_2',
  drivers: [
    pace({ driver: SLOW_DRIVER, long_run_pace_gap_ms: 800, stints: [stint({ compound: 'HARD' })] }),
    pace({ driver: FAST_DRIVER, long_run_pace_gap_ms: 0 }),
    pace({ driver: MID_DRIVER, long_run_pace_gap_ms: 400, team: null, stints: [] }),
    pace({ driver: IDLE_DRIVER, long_run_pace_gap_ms: null, stints: [] }),
  ],
}

export const PRACTICE_ONE: SessionPace = {
  type: 'practice_1',
  drivers: [pace({ driver: FAST_DRIVER, long_run_pace_gap_ms: 0 })],
}

export const QUALIFYING_PACE: SessionPace = {
  type: 'qualifying',
  drivers: [pace({ driver: FAST_DRIVER, long_run_pace_gap_ms: 0 })],
}

export const RACE_PACE: RacePaceResponse = {
  season: 2031,
  round: 4,
  sessions: [PRACTICE_ONE, PRACTICE_TWO, QUALIFYING_PACE],
  weather: null,
}

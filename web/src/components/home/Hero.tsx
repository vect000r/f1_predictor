import {
  useChampionshipPrediction,
  useDriverStandings,
  useSchedule,
  useStatus,
} from '../../api/queries'
import type { DriverStandingRow, RaceSummary } from '../../api/types'
import { formatDate, formatPoints } from '../../lib/format'
import { buildHeadlines, scheduledRaces } from '../../lib/headlines'
import BigNumeral from '../editorial/BigNumeral'
import Kicker from '../editorial/Kicker'
import Lede from '../editorial/Lede'
import RuledColumns from '../editorial/RuledColumns'
import Headline from '../motion/Headline'
import ErrorMessage from '../states/ErrorMessage'
import Loading from '../states/Loading'

const NAME_CLASS = 'mt-2 font-display text-[30px] font-bold leading-tight'
const LABEL_CLASS = 'text-[13px] font-semibold uppercase tracking-[0.14em]'

function LeaderBlock({ row, isFinal }: { row: DriverStandingRow; isFinal: boolean }) {
  const { driver, constructor, points } = row
  return (
    <section aria-label={isFinal ? 'Champion' : 'Championship leader'}>
      <Kicker>{isFinal ? 'Champion' : 'Leader'}</Kicker>
      <BigNumeral prefix="P">1</BigNumeral>
      <p className={NAME_CLASS}>
        {driver.given_name} {driver.family_name}
      </p>
      <p className={LABEL_CLASS}>
        {constructor && `${constructor.name} · `}
        {formatPoints(points)} pts
      </p>
    </section>
  )
}

function OpenerBlock({ race }: { race: RaceSummary }) {
  return (
    <section aria-label="Next race">
      <Kicker>Next race · Round</Kicker>
      <BigNumeral>{race.round}</BigNumeral>
      <p className={NAME_CLASS}>{race.name}</p>
      <p className={LABEL_CLASS}>
        <time dateTime={race.date}>{formatDate(race.date)}</time>
      </p>
    </section>
  )
}

export default function Hero() {
  const status = useStatus()
  const season = status.data?.season ?? undefined
  const standings = useDriverStandings(status.data?.standings_season ?? undefined)
  const schedule = useSchedule(season)
  const championship = useChampionshipPrediction(season)
  const isLoading =
    status.isPending || standings.isLoading || schedule.isLoading || championship.isLoading
  if (isLoading) return <Loading />

  const { kicker, headline, emphasis, lede } = buildHeadlines({
    status: status.data,
    standings: standings.data,
    schedule: schedule.data,
    championship: championship.data,
  })
  const isPreSeason = status.data?.phase === 'pre_season'
  const opener = isPreSeason ? scheduledRaces(schedule.data)[0] : undefined
  const leader =
    !isPreSeason && standings.data?.season === season ? standings.data?.standings[0] : undefined
  const isFinal = status.data?.phase === 'off_season' || championship.data?.state === 'final'

  return (
    <div className="border-b border-jet pt-4 pb-6">
      <RuledColumns template="1.4fr 1fr">
        <div className="space-y-4">
          <Kicker>{kicker}</Kicker>
          <Headline emphasis={emphasis}>{headline}</Headline>
          {lede && <Lede>{lede}</Lede>}
          {status.isError && <ErrorMessage />}
        </div>
        {leader && <LeaderBlock row={leader} isFinal={isFinal} />}
        {opener && <OpenerBlock race={opener} />}
      </RuledColumns>
    </div>
  )
}

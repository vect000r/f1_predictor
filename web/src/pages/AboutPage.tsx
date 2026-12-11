import { Link } from 'react-router'
import AboutSection from '../components/about/AboutSection'
import ExternalLink from '../components/about/ExternalLink'
import FactFigures from '../components/about/FactFigures'
import MethodDiagram from '../components/about/MethodDiagram'
import Kicker from '../components/editorial/Kicker'
import Lede from '../components/editorial/Lede'
import PullQuote from '../components/editorial/PullQuote'
import RuledColumns from '../components/editorial/RuledColumns'
import Reveal from '../components/motion/Reveal'
import { DISCLAIMER, SITE_NAME } from '../lib/site'

const STAGGER_SECONDS = 0.2

export default function AboutPage() {
  return (
    <div className="space-y-10 md:space-y-12">
      <header className="space-y-3 border-b-[3px] border-double border-jet pb-6">
        <Kicker>About</Kicker>
        <h1 className="text-[44px] font-black leading-[0.95] tracking-[-0.03em] md:text-[76px]">
          About <em className="text-jasper">{SITE_NAME}</em>
        </h1>
        <Lede>
          A non-commercial fan and portfolio project that follows Formula 1 from the 2026
          regulations onward, with machine-learning predictions for races and the championship.
        </Lede>
      </header>
      <FactFigures />
      <Reveal>
        <MethodDiagram />
      </Reveal>
      <RuledColumns template="1.4fr 1fr">
        <div className="space-y-8">
          <AboutSection title="The race model">
            <p>
              A machine-learning model learns from past results: each driver&apos;s recent form and
              experience, how they compare with their teammate, how strong their team is and their
              record at the circuit. Once qualifying is done, it also uses the qualifying result and
              the starting grid.
            </p>
            <p>
              It simulates each race many times. The share of simulations in which a driver wins,
              reaches the podium or scores points is the percentage you see. Each driver also gets a
              chance of not finishing.
            </p>
            <PullQuote>Each race is predicted using only the data from before it.</PullQuote>
            <p>
              If the model is unavailable, a simpler method takes over and shows no percentages.
              Once qualifying is done, the predicted finishing order is the qualifying order. Before
              that, drivers are ordered by their average finishing position over their most recent
              completed races. Ties go to the driver who is better placed in the championship, then
              to the driver id, and drivers without a result yet come last.
            </p>
            <p>
              The error of the simpler method is measured on past races: each race is predicted
              using only the data from before it, plus its own qualifying when the prediction is
              based on qualifying, and then compared with the actual result.
            </p>
          </AboutSection>
          <AboutSection title="The championship model" delay={STAGGER_SECONDS}>
            <p>
              The model simulates every remaining race and sprint many times and adds the points to
              the current standings. How often a driver or a team ends up on top is their title
              chance.
            </p>
            <p>
              In the simpler method, projected points are a driver&apos;s current points, plus the
              remaining races times their average points per completed race, plus the remaining
              sprints times their average points per completed sprint. Projected positions rank by
              projected points, then by current points.
            </p>
            <p>
              A driver who is missing from a completed race counts as 0 points for that race, so
              the average of a mid-season replacement driver is diluted and a driver who has left
              is still projected for the remaining races.
            </p>
            <p>
              The error of the simpler method is measured only on complete seasons: at several
              points during such a season the projection is compared with the final standings.
              Until a complete season exists, no championship error is shown, and the Predictions
              page says so.
            </p>
          </AboutSection>
          <AboutSection title="Accuracy and limits" delay={STAGGER_SECONDS * 2}>
            <p>
              The{' '}
              <Link to="/predictions" className="underline hover:text-pennred">
                Predictions page
              </Link>{' '}
              shows how accurate past predictions have been. Rookies have little history, so their
              estimates are rougher, and a crash, a failure or sudden rain can upset any forecast.
            </p>
            <PullQuote>
              Percentages are calibrated against past races. They are estimates, not certainties.
            </PullQuote>
          </AboutSection>
        </div>
        <aside aria-label="Data sources" className="space-y-8">
          <AboutSection title="Data and licences">
            <p>
              Results, schedules and standings come from{' '}
              <ExternalLink href="https://github.com/jolpica/jolpica-f1">Jolpica-F1</ExternalLink>,
              licensed{' '}
              <ExternalLink href="https://creativecommons.org/licenses/by-nc-sa/4.0/">
                CC BY-NC-SA 4.0
              </ExternalLink>
              . <ExternalLink href="https://openf1.org">OpenF1</ExternalLink> is used as a
              fallback; its data is for non-commercial use.
            </p>
            <p>
              The code is released under the MIT licence. Data files in the repository are under CC
              BY-NC-SA 4.0. The source is on{' '}
              <ExternalLink href="https://github.com/vect000r/f1_predictor">GitHub</ExternalLink>.
            </p>
          </AboutSection>
          <AboutSection title="When the data refreshes" delay={STAGGER_SECONDS}>
            <p>
              The calendar is checked daily during the season and weekly in the off-season.
              Results are checked every hour around each session, mainly about one hour and three
              hours after it ends and again the next morning. Recent rounds are re-checked daily for a week to pick up corrections such as
              penalties, and the whole season is re-synced weekly.
            </p>
          </AboutSection>
          <AboutSection title="Disclaimer" delay={STAGGER_SECONDS * 2}>
            <p>{DISCLAIMER}</p>
          </AboutSection>
        </aside>
      </RuledColumns>
    </div>
  )
}

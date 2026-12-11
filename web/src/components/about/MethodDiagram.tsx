import SectionTitle from '../editorial/SectionTitle'

const STEPS = [
  { title: 'Data', caption: 'Jolpica-F1 is the primary source, with OpenF1 as the fallback.' },
  { title: 'Sync', caption: 'Results are checked every hour around each session.' },
  { title: 'Database', caption: 'The schedule, results and standings are stored in one place.' },
  {
    title: 'Predictions',
    caption:
      'The race order comes from qualifying or recent form, the championship from points per race.',
  },
  { title: 'This site', caption: 'Both predictions are shown next to their measured errors.' },
]

export default function MethodDiagram() {
  return (
    <section>
      <SectionTitle id="method-heading">From results to predictions</SectionTitle>
      <ol aria-labelledby="method-heading" className="grid border-t border-jet md:grid-cols-5">
        {STEPS.map(({ title, caption }, index) => (
          <li
            key={title}
            className="flex gap-4 border-b border-jet py-4 md:flex-col md:gap-2 md:border-r md:px-4 md:first:pl-0 md:last:border-r-0 md:last:pr-0"
          >
            <span
              aria-hidden="true"
              className="w-8 shrink-0 font-display text-[44px] font-black leading-none text-pennred"
            >
              {index + 1}
            </span>
            <div>
              <h3 className="text-lg font-bold">{title}</h3>
              <p className="text-sm">{caption}</p>
            </div>
          </li>
        ))}
      </ol>
    </section>
  )
}

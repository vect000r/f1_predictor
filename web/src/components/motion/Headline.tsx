import { usePrefersReducedMotion } from '../../lib/motion'
import { cn } from '../../lib/utils'
import { TextAnimate } from '../magicui/text-animate'

interface HeadlineProps {
  children: string
  emphasis?: string
  className?: string
}

const HEADLINE_CLASS =
  'font-display text-[44px] font-black leading-[0.95] tracking-[-0.03em] md:text-[76px]'

function AnimatedWords({ text }: { text: string }) {
  return (
    <TextAnimate
      as="span"
      animation="blurInUp"
      startOnView={false}
      accessible={false}
      duration={0.6}
    >
      {text}
    </TextAnimate>
  )
}

export default function Headline({ children, emphasis, className }: HeadlineProps) {
  const reduced = usePrefersReducedMotion()
  const words = (text: string) => (reduced ? text : <AnimatedWords text={text} />)
  return (
    <h1
      aria-label={emphasis ? `${children} ${emphasis}` : children}
      className={cn(HEADLINE_CLASS, className)}
    >
      {words(children)}
      {emphasis && (
        <>
          {' '}
          <em className="text-jasper">{words(emphasis)}</em>
        </>
      )}
    </h1>
  )
}

import { constructorColor } from '../lib/colors'
import type { ConstructorRef, DriverRef } from '../api/types'

const DEFAULT_SIZE = 40
const FONT_SIZE_RATIO = 0.4

interface DriverAvatarProps {
  driver: Pick<DriverRef, 'given_name' | 'family_name'>
  constructor: Pick<ConstructorRef, 'id'> | null
  size?: number
}

export default function DriverAvatar({ driver, constructor, size = DEFAULT_SIZE }: DriverAvatarProps) {
  const { background, foreground } = constructorColor(constructor?.id)
  const initials = `${driver.given_name.charAt(0)}${driver.family_name.charAt(0)}`.toUpperCase()
  return (
    <span
      role="img"
      aria-label={`${driver.given_name} ${driver.family_name}`}
      className="inline-flex shrink-0 items-center justify-center rounded-full font-bold"
      style={{
        width: size,
        height: size,
        fontSize: size * FONT_SIZE_RATIO,
        backgroundColor: background,
        color: foreground,
      }}
    >
      {initials}
    </span>
  )
}

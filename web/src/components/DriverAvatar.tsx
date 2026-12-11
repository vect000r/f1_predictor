import type { DriverRef } from '../api/types'

const DEFAULT_SIZE = 40
const FONT_SIZE_RATIO = 0.4

interface DriverAvatarProps {
  driver: Pick<DriverRef, 'given_name' | 'family_name'>
  size?: number
}

export default function DriverAvatar({ driver, size = DEFAULT_SIZE }: DriverAvatarProps) {
  const initials = `${driver.given_name.charAt(0)}${driver.family_name.charAt(0)}`.toUpperCase()
  return (
    <span
      role="img"
      aria-label={`${driver.given_name} ${driver.family_name}`}
      className="inline-flex shrink-0 items-center justify-center border border-jet font-sans font-bold text-jet"
      style={{ width: size, height: size, fontSize: size * FONT_SIZE_RATIO }}
    >
      {initials}
    </span>
  )
}

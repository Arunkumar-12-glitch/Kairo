// A small, deliberate icon set drawn on a 20px grid with 1.75px strokes. Decorative unless given a label.

const PATHS = {
  check: 'M4.5 10.5l3.5 3.5 7.5-8',
  circle: 'M10 3.5a6.5 6.5 0 1 0 0 13 6.5 6.5 0 0 0 0-13z',
  alert: 'M10 6.5v4.5M10 13.5v.01M10 2.75l7.5 13.5h-15z',
  info: 'M10 9v5M10 6.5v.01M10 2.75a7.25 7.25 0 1 0 0 14.5 7.25 7.25 0 0 0 0-14.5z',
  chevronDown: 'M6 8l4 4 4-4',
  chevronRight: 'M8 6l4 4-4 4',
  home: 'M3.5 9L10 3.5 16.5 9v7.5h-4.5v-4.5H8v4.5H3.5z',
  signOut: 'M8 4H4.5v12H8M12 6.5L15.5 10 12 13.5M15.5 10H7.5',
  menu: 'M3.5 6h13M3.5 10h13M3.5 14h13',
  close: 'M5 5l10 10M15 5L5 15',
  eye: 'M2.5 10s2.75-5.5 7.5-5.5 7.5 5.5 7.5 5.5-2.75 5.5-7.5 5.5S2.5 10 2.5 10zM10 7.75a2.25 2.25 0 1 0 0 4.5 2.25 2.25 0 0 0 0-4.5z',
  eyeOff: 'M3 3l14 14M8.4 5.2A7 7 0 0 1 10 4.5c4.75 0 7.5 5.5 7.5 5.5a13 13 0 0 1-2 2.6M12 15.1a6 6 0 0 1-2 .4C5.25 15.5 2.5 10 2.5 10a13 13 0 0 1 3.1-3.6',
  building: 'M4 16.5V4.5l7-2v14M11 7.5l5 1.5v7.5M2.5 16.5h15M7 7h1M7 10h1M7 13h1',
  grid: 'M3.5 3.5h5v5h-5zM11.5 3.5h5v5h-5zM3.5 11.5h5v5h-5zM11.5 11.5h5v5h-5z',
  map: 'M5 6.5a2 2 0 1 0 0-4 2 2 0 0 0 0 4zM15 11.5a2 2 0 1 0 0-4 2 2 0 0 0 0 4zM6 17.5a2 2 0 1 0 0-4 2 2 0 0 0 0 4zM6.6 5.6l6.8 3.3M13.3 10.9l-5.6 3.8',
  chart: 'M3.5 3.5v13h13M6.5 12.5l3-3.5 2.5 2 4-5',
  clock: 'M10 6v4l2.5 2.5M10 2.75a7.25 7.25 0 1 0 0 14.5 7.25 7.25 0 0 0 0-14.5z',
  users: 'M7.5 9.5a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM2.5 16.5c0-2.75 2.25-4.5 5-4.5s5 1.75 5 4.5M13 3.75a3 3 0 0 1 0 5.5M15 12.25c1.5.6 2.5 2 2.5 4.25',
} as const

export type IconName = keyof typeof PATHS

interface IconProps {
  name: IconName
  size?: number
  label?: string
  className?: string
}

export function Icon({ name, size = 20, label, className }: IconProps) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 20 20"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.75}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      role={label ? 'img' : undefined}
      aria-label={label}
      aria-hidden={label ? undefined : true}
      focusable="false"
    >
      <path d={PATHS[name]} />
    </svg>
  )
}

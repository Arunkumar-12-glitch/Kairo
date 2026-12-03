import { initials } from '../people'

/** A person's initial on their department's colour. */
export function Avatar({ name, hue, size = 24 }: { name: string; hue: string; size?: number }) {
  return (
    <span
      className="avatar"
      style={{ width: size, height: size, fontSize: Math.round(size * 0.46), color: hue, background: `color-mix(in srgb, ${hue} 14%, #fff)` }}
      aria-hidden
    >
      {initials(name)}
    </span>
  )
}

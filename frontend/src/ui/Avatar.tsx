import styles from './Avatar.module.css'

/** Initials on a neutral tint chosen from the person's id, so the same person always looks the same. */
const TINTS = [250, 200, 160, 120, 80, 40, 10, 320, 290]

function initials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean)
  const letters = parts.length > 1 ? parts[0][0] + parts[parts.length - 1][0] : (parts[0] ?? '?').slice(0, 2)
  return letters.toUpperCase()
}

function hueFor(id: string): number {
  let h = 0
  for (const ch of id) h = (h * 31 + ch.charCodeAt(0)) >>> 0
  return TINTS[h % TINTS.length]
}

export function Avatar({ id, name, size = 28 }: { id: string; name: string; size?: number }) {
  return (
    <span
      className={styles.avatar}
      style={{ width: size, height: size, fontSize: size * 0.4, ['--avatar-h' as string]: hueFor(id) }}
      aria-hidden="true"
    >
      {initials(name)}
    </span>
  )
}

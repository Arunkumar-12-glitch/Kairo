import styles from './Wordmark.module.css'

/** Kairo's own mark, used only on platform screens (sign-in, sign-up, control). Tenants see their own brand. */
export function Wordmark() {
  return (
    <span className={styles.wordmark}>
      <svg viewBox="0 0 24 24" width="24" height="24" aria-hidden="true">
        <rect width="24" height="24" rx="6" fill="var(--fg-1)" />
        <path d="M8.25 6v12M8.25 12l6.75-6M10.5 9.75l5.25 8.25" stroke="var(--bg-surface)" strokeWidth="2.25"
          fill="none" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      <span>Kairo</span>
    </span>
  )
}

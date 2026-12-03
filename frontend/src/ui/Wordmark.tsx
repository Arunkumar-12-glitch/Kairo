import styles from './Wordmark.module.css'

/** Kairo's own mark, used only on platform screens (sign-in, sign-up, control), always on the band. */
export function Wordmark() {
  return (
    <span className={styles.wordmark}>
      <svg viewBox="0 0 28 28" width="28" height="28" aria-hidden="true">
        <rect width="28" height="28" rx="6" fill="var(--field-ink)" />
        <path d="M9.5 7v14M9.5 14l8-7M12.25 11.6l6.25 9.4" stroke="var(--field)" strokeWidth="2.5" fill="none"
          strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      <span>Kairo</span>
    </span>
  )
}

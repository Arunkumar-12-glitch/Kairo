import styles from './PendingScreen.module.css'

/** Shown by the router when a screen takes longer than a second to load (for example while the session is retried). */
export function PendingScreen() {
  return (
    <div className={styles.pending} role="status">
      <span className={styles.bar} aria-hidden="true" />
      <span className="visually-hidden">Loading Kairo</span>
    </div>
  )
}

import type { ReactNode } from 'react'

import styles from './Table.module.css'

/** The one table style. Inside a Panel it runs edge to edge (Panel.module.css). */
export function Table({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <div className={styles.wrap} data-table="">
      <table className={`${styles.table} ${className ?? ''}`}>{children}</table>
    </div>
  )
}

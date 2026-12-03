import type { ReactNode } from 'react'

import { Icon } from './Icon'
import styles from './InlineAlert.module.css'

interface Props {
  tone?: 'info' | 'warning' | 'error'
  title?: string
  children: ReactNode
}

/** Errors are announced (role=alert); info and warnings are not, so they don't interrupt. */
export function InlineAlert({ tone = 'info', title, children }: Props) {
  return (
    <div className={`${styles.alert} ${tone !== 'info' ? styles[tone] : ''}`} role={tone === 'error' ? 'alert' : undefined}>
      <Icon name={tone === 'info' ? 'info' : 'alert'} size={18} />
      <div>
        {title && <p className={styles.title}>{title}</p>}
        <div>{children}</div>
      </div>
    </div>
  )
}

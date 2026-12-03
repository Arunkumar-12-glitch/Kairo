import type { ReactNode } from 'react'
import { Button as AriaButton, type ButtonProps as AriaButtonProps } from 'react-aria-components'

import styles from './Button.module.css'
import { Spinner } from './Spinner'

export type ButtonVariant = 'primary' | 'secondary' | 'quiet' | 'danger'

export interface ButtonProps extends Omit<AriaButtonProps, 'className' | 'children'> {
  variant?: ButtonVariant
  size?: 's' | 'm'
  fullWidth?: boolean
  children: ReactNode
  className?: string
}

/** One primary button per screen. Pending keeps the width and shows a spinner; the label stays for screen readers. */
export function Button({ variant = 'secondary', size = 'm', fullWidth, isPending, className = '', children, ...rest }: ButtonProps) {
  const classes = [styles.button, styles[variant], size === 's' && styles.s, fullWidth && styles.full,
    isPending && styles.pending, className].filter(Boolean).join(' ')
  return (
    <AriaButton {...rest} isPending={isPending} className={classes}>
      <span className={styles.label}>{children}</span>
      {isPending && <Spinner className={styles.spinner} />}
    </AriaButton>
  )
}

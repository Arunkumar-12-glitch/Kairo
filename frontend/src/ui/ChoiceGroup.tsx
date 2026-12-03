import type { ReactNode } from 'react'
import { Label, Radio, RadioGroup, type RadioGroupProps } from 'react-aria-components'

import styles from './ChoiceGroup.module.css'

export interface Choice {
  value: string
  title: string
  detail?: ReactNode
}

interface Props extends Omit<RadioGroupProps, 'className' | 'children'> {
  label: string
  choices: Choice[]
}

/** A radio group drawn as selectable rows, for choices that need a sentence of explanation. */
export function ChoiceGroup({ label, choices, ...rest }: Props) {
  return (
    <RadioGroup {...rest} className={styles.group}>
      <Label className={styles.legend}>{label}</Label>
      <div className={styles.options}>
        {choices.map((c) => (
          <Radio key={c.value} value={c.value} className={styles.option}>
            <span className={styles.dot} aria-hidden="true" />
            <span className={styles.text}>
              <span className={styles.title}>{c.title}</span>
              {c.detail && <span className={styles.detail}>{c.detail}</span>}
            </span>
          </Radio>
        ))}
      </div>
    </RadioGroup>
  )
}

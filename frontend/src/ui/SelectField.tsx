import { type ReactNode, useId } from 'react'

import styles from './Field.module.css'

export interface SelectOption {
  value: string
  label: string
}

interface Props {
  label: string
  value: string
  onChange: (value: string) => void
  options: SelectOption[]
  description?: ReactNode
  placeholder?: string
  isRequired?: boolean
  isDisabled?: boolean
  name?: string
}

/** A native select drawn like the text field: keyboard, screen reader and mobile behaviour come for free. */
export function SelectField({ label, value, onChange, options, description, placeholder, isRequired, isDisabled, name }: Props) {
  const id = useId()
  return (
    <div className={styles.field}>
      <label htmlFor={id} className={styles.label}>{label}</label>
      <div className={`${styles.control} ${styles.selectControl}`}>
        <select id={id} name={name} className={`${styles.input} ${styles.select}`} value={value} required={isRequired}
          disabled={isDisabled} onChange={(e) => onChange(e.target.value)}
          aria-describedby={description ? `${id}-d` : undefined}>
          {placeholder !== undefined && <option value="" disabled>{placeholder}</option>}
          {options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
        </select>
      </div>
      {description && <p id={`${id}-d`} className={styles.description}>{description}</p>}
    </div>
  )
}

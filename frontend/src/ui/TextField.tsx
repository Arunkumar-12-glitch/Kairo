import { type ReactNode, useState } from 'react'
import {
  Button as AriaButton,
  FieldError,
  Input,
  Label,
  Text,
  TextField as AriaTextField,
  type TextFieldProps as AriaTextFieldProps,
} from 'react-aria-components'

import styles from './Field.module.css'
import { Icon } from './Icon'

export interface TextFieldProps extends Omit<AriaTextFieldProps, 'className' | 'children'> {
  label: string
  description?: ReactNode
  optional?: boolean
  placeholder?: string
  prefix?: string
  /** Shown under the field; server errors arrive through the parent Form's validationErrors. */
  errorMessage?: string
}

/** Label above, description below, error below that. The label is always visible. */
export function TextField({ label, description, optional, placeholder, prefix, errorMessage, type, ...rest }: TextFieldProps) {
  const [revealed, setRevealed] = useState(false)
  const isPassword = type === 'password'
  return (
    <AriaTextField {...rest} type={isPassword && revealed ? 'text' : type} className={styles.field}>
      <Label className={styles.label}>
        {label}
        {optional && <span className={styles.optional}> (optional)</span>}
      </Label>
      <div className={styles.control}>
        {prefix && <span className={styles.prefix} aria-hidden="true">{prefix}</span>}
        <Input className={styles.input} placeholder={placeholder} />
        {isPassword && (
          <span className={styles.adornment}>
            <AriaButton
              className={styles.reveal}
              onPress={() => setRevealed((r) => !r)}
              aria-label={revealed ? 'Hide password' : 'Show password'}
              aria-pressed={revealed}
            >
              <Icon name={revealed ? 'eyeOff' : 'eye'} size={18} />
            </AriaButton>
          </span>
        )}
      </div>
      {description && <Text slot="description" className={styles.description}>{description}</Text>}
      <FieldError className={styles.error}>
        {({ validationErrors }) => (
          <>
            <Icon name="alert" size={16} />
            <span>{errorMessage ?? validationErrors.join(' ')}</span>
          </>
        )}
      </FieldError>
    </AriaTextField>
  )
}

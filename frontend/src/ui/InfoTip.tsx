import { Button, Dialog, DialogTrigger, Popover } from 'react-aria-components'

import { Icon } from './Icon'
import styles from './InfoTip.module.css'

/** A small "what does this mean?" button next to a label; opens a short explanation. */
export function InfoTip({ label, children }: { label: string; children: string }) {
  return (
    <DialogTrigger>
      <Button className={styles.button} aria-label={`What is ${label.toLowerCase()}?`}>
        <Icon name="info" size={14} />
      </Button>
      <Popover className={styles.popover} placement="bottom start" offset={6}>
        <Dialog className={styles.dialog} aria-label={label}>
          <p className={styles.title}>{label}</p>
          <p className={styles.text}>{children}</p>
        </Dialog>
      </Popover>
    </DialogTrigger>
  )
}

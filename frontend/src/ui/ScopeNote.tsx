import { Icon } from './Icon'
import { InfoTip } from './InfoTip'
import styles from './ScopeNote.module.css'

export interface Scope {
  roles: string[]
  whole_company: boolean
  departments: string[]
  departments_total: number
}

const list = (xs: string[]) => (xs.length <= 2 ? xs.join(' and ') : `${xs.slice(0, -1).join(', ')} and ${xs[xs.length - 1]}`)

/** Says, under a page title, whose data the reader is looking at. Shown only when the view is limited. */
export function ScopeNote({ scope, explain }: { scope: Scope; explain: string }) {
  if (scope.whole_company) return null
  const n = scope.departments.length
  return (
    <p className={styles.note}>
      <Icon name="eye" size={14} />
      <span>
        {n === 0
          ? 'Your roles give you no department data yet.'
          : <>You're seeing {list(scope.departments)} ({n} of {scope.departments_total} departments)
              {scope.roles.length > 0 && <>, as {list(scope.roles)}</>}.</>}
      </span>
      <InfoTip label="What you can see">{explain}</InfoTip>
    </p>
  )
}

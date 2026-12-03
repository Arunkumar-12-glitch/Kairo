import type { ReactNode } from 'react'
import {
  Header,
  Menu as AriaMenu,
  MenuSection as AriaMenuSection,
  type MenuSectionProps,
  MenuItem as AriaMenuItem,
  type MenuItemProps,
  MenuTrigger,
  Popover,
  type PopoverProps,
} from 'react-aria-components'

import styles from './Menu.module.css'

interface MenuProps {
  trigger: ReactNode
  label: string
  header?: ReactNode
  placement?: PopoverProps['placement']
  children: ReactNode
}

/** Trigger + popover menu. Arrow keys, typeahead and Escape come from React Aria. */
export function Menu({ trigger, label, header, placement = 'top start', children }: MenuProps) {
  return (
    <MenuTrigger>
      {trigger}
      <Popover placement={placement} className={styles.popover} offset={6}>
        {header && <div className={styles.header}>{header}</div>}
        <AriaMenu aria-label={label} className={styles.menu}>
          {children}
        </AriaMenu>
      </Popover>
    </MenuTrigger>
  )
}

export function MenuItem(props: Omit<MenuItemProps, 'className'>) {
  return <AriaMenuItem {...props} className={styles.item} />
}

/** A labelled group of items; with selectionMode="single" its items behave as radio items. */
type SectionProps<T> = Omit<MenuSectionProps<T>, 'className' | 'children'> & { title: string; children: ReactNode }

export function MenuSection<T extends object>({ title, children, ...props }: SectionProps<T>) {
  return (
    <AriaMenuSection {...props} className={styles.section}>
      <Header className={styles.sectionHeader}>{title}</Header>
      {children}
    </AriaMenuSection>
  )
}

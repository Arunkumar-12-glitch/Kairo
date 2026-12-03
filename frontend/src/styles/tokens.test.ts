// Every semantic text/background pair meets WCAG 2.2 AA in both colour modes (critique 1: CI contrast check).
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'

import { type Oklch, contrast } from '../theme/color'

const source = readFileSync(resolve(import.meta.dirname, 'tokens.css'), 'utf8')

function block(selector: string): Record<string, Oklch> {
  const start = source.indexOf(`${selector} {`)
  const body = source.slice(start, source.indexOf('\n}', start))
  const out: Record<string, Oklch> = {}
  for (const m of body.matchAll(/--([\w-]+):\s*oklch\(([\d.]+) ([\d.]+) ([\d.]+)\)/g)) {
    out[m[1]] = { l: Number(m[2]), c: Number(m[3]), h: Number(m[4]) }
  }
  return out
}

const light = block(':root')
const modes = { light, dark: { ...light, ...block(":root[data-color-mode='dark']") } }

const TEXT = [
  ['fg-1', 'bg-plane'], ['fg-1', 'bg-surface'], ['fg-1', 'bg-hover'], ['fg-2', 'bg-plane'], ['fg-2', 'bg-surface'],
  ['fg-2', 'bg-sunken'], ['fg-3', 'bg-surface'], ['fg-3', 'bg-plane'], ['fg-inverse', 'bg-inverse'],
  ['cause-fg', 'cause-bg'], ['cause-fg', 'bg-surface'], ['affected-fg', 'affected-bg'],
  ['affected-fg', 'bg-surface'], ['good-fg', 'good-bg'], ['good-fg', 'bg-surface'], ['sandbox-fg', 'sandbox-bg'],
] as const
const MARKS = [
  ['line-strong', 'bg-surface'], ['line-strong', 'bg-plane'], ['cause-line', 'bg-surface'],
  ['affected-line', 'bg-surface'], ['good-line', 'bg-surface'],
] as const

describe.each(Object.entries(modes))('%s mode', (_, tokens) => {
  it.each(TEXT)('%s on %s is at least 4.5:1', (fg, bg) => {
    expect(contrast(tokens[fg], tokens[bg])).toBeGreaterThanOrEqual(4.5)
  })
  it.each(MARKS)('%s on %s is at least 3:1', (fg, bg) => {
    expect(contrast(tokens[fg], tokens[bg])).toBeGreaterThanOrEqual(3)
  })
})

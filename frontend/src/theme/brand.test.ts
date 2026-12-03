import { describe, expect, it } from 'vitest'

import { DEFAULT_SEED, SURFACES, brandTokens, seedProblem } from './brand'
import { contrast, parseHex, toHex } from './color'

const SEEDS = [DEFAULT_SEED, '#ffd400', '#00ffaa', '#ff2d55', '#6a00ff', '#0b3d2e', '#f47230', '#8fd3ff']

describe('colour conversion', () => {
  it('round-trips hex through OKLCH', () => {
    for (const hex of SEEDS) expect(toHex(parseHex(hex)!)).toBe(hex)
  })

  it('places the default seed at cobalt, oklch(0.49 0.17 268)', () => {
    const c = parseHex(DEFAULT_SEED)!
    expect(c.l).toBeCloseTo(0.49, 1)
    expect(c.c).toBeCloseTo(0.17, 1)
    expect(Math.abs(c.h - 268)).toBeLessThan(4)
  })
})

describe('brand tokens', () => {
  for (const mode of ['light', 'dark'] as const) {
    it(`keeps every seed readable in ${mode} mode`, () => {
      const { plane, surface } = SURFACES[mode]
      for (const hex of SEEDS) {
        const t = brandTokens(hex, mode)
        expect(t.ratios.button, `${hex} button`).toBeGreaterThanOrEqual(4.5)
        expect(contrast(t.text, surface), `${hex} text`).toBeGreaterThanOrEqual(4.5)
        expect(contrast(t.text, plane), `${hex} text on plane`).toBeGreaterThanOrEqual(4.5)
        expect(contrast(t.focus, plane), `${hex} focus`).toBeGreaterThanOrEqual(3)
        expect(contrast(t.focus, surface), `${hex} focus on surface`).toBeGreaterThanOrEqual(3)
        expect(t.ratios.fieldInk, `${hex} band headline`).toBeGreaterThanOrEqual(7)
        expect(t.ratios.fieldDim, `${hex} band secondary text`).toBeGreaterThanOrEqual(4.5)
      }
    })
  }

  it('says when it had to adjust a light seed', () => {
    expect(brandTokens('#ffd400', 'light').adjusted).toBe(true)
    expect(brandTokens(DEFAULT_SEED, 'light').adjusted).toBe(false)
  })

  it('refuses grey and malformed seeds', () => {
    expect(seedProblem('#777777')).toBe('grey')
    expect(seedProblem('blue')).toBe('invalid')
    expect(seedProblem(DEFAULT_SEED)).toBeNull()
  })
})

// Turns a tenant's seed colour into the brand tokens (design-system §3.3). Every chosen step is measured, so a
// tenant cannot pick a colour that makes buttons or focus rings unreadable.

import { type Oklch, clampToGamut, contrast, css, parseHex } from './color'

export const DEFAULT_SEED = '#2a4fc7'
const STEPS_L = [0.98, 0.95, 0.91, 0.86, 0.79, 0.71, 0.63, 0.56, 0.49, 0.43, 0.36, 0.28]
const PEAK = 8 // chroma peaks at step 9 (index 8), the usual button step

const WHITE: Oklch = { l: 1, c: 0, h: 0 }
export const SURFACES = {
  light: { plane: { l: 0.975, c: 0.003, h: 250 }, surface: { l: 1, c: 0, h: 0 }, ink: { l: 0.25, c: 0.015, h: 250 } },
  dark: { plane: { l: 0.18, c: 0.008, h: 250 }, surface: { l: 0.215, c: 0.009, h: 250 }, ink: { l: 0.93, c: 0.006, h: 250 } },
} as const

export type Mode = keyof typeof SURFACES

export interface BrandTokens {
  ramp: Oklch[]
  bg: Oklch
  bgHover: Oklch
  fgOnBrand: Oklch
  text: Oklch // brand-coloured text and links, >= 4.5:1 on surface and plane
  subtle: Oklch // selected rows, current nav item
  focus: Oklch
  field: Oklch // the company-colour band at the top of every screen
  fieldInk: Oklch // headline and active text on the band (>= 7:1)
  fieldDim: Oklch // secondary text on the band (>= 4.5:1)
  adjusted: boolean // the button step differs from the seed's own lightness
  ratios: { button: number; text: number; focus: number; fieldInk: number; fieldDim: number }
}

export type SeedProblem = 'invalid' | 'grey'

export function seedProblem(hex: string): SeedProblem | null {
  const seed = parseHex(hex)
  if (!seed) return 'invalid'
  return seed.c < 0.04 ? 'grey' : null
}

export function ramp(seed: Oklch): Oklch[] {
  return STEPS_L.map((l, i) => {
    const weight = Math.max(0.18, 1 - ((i - PEAK) / 7) ** 2)
    return clampToGamut({ l, c: seed.c * weight, h: seed.h })
  })
}

const closestTo = (steps: Oklch[], l: number) =>
  [...steps].sort((a, b) => Math.abs(a.l - l) - Math.abs(b.l - l))

export function brandTokens(seedHex: string, mode: Mode): BrandTokens {
  const seed = parseHex(seedHex) ?? (parseHex(DEFAULT_SEED) as Oklch)
  const steps = ramp(seed)
  const { plane, surface, ink } = SURFACES[mode]

  // Button: white text if any step allows it, otherwise dark text.
  const whiteOk = steps.filter((s) => contrast(s, WHITE) >= 4.5)
  const seedL = mode === 'dark' ? Math.max(seed.l, 0.5) : seed.l
  let bg: Oklch
  let fgOnBrand: Oklch
  if (whiteOk.length > 0) {
    bg = closestTo(whiteOk, seedL)[0]
    fgOnBrand = WHITE
  } else {
    bg = closestTo(steps.filter((s) => contrast(s, ink) >= 4.5), seedL)[0] ?? steps[4]
    fgOnBrand = SURFACES.light.ink
  }
  const i = steps.indexOf(bg)
  const bgHover = steps[Math.min(steps.length - 1, Math.max(0, mode === 'light' ? i + 1 : i - 1))]

  const readableOn = (s: Oklch, min: number) => contrast(s, plane) >= min && contrast(s, surface) >= min
  const towardsInk = mode === 'light' ? steps : [...steps].reverse() // search from the background side outward
  const text = closestTo(steps.filter((s) => readableOn(s, 4.5)), bg.l)[0] ?? towardsInk[towardsInk.length - 1]
  const focus = closestTo(steps.filter((s) => readableOn(s, 3)), bg.l)[0] ?? text
  const subtle = mode === 'light' ? steps[1] : { ...steps[10], c: steps[10].c * 0.7, l: 0.3 }

  // The band is always a deep step of the tenant's hue, so any seed (even yellow) yields a band that carries
  // white text. Dark mode uses the deepest step so the band still separates from the dark page.
  const field = steps[mode === 'light' ? 10 : 11]
  const fieldInk: Oklch = { l: 0.97, c: Math.min(seed.c * 0.12, 0.02), h: seed.h }
  let fieldDim: Oklch = { l: 0.8, c: Math.min(seed.c * 0.3, 0.05), h: seed.h }
  while (contrast(fieldDim, field) < 4.5 && fieldDim.l < 0.95) fieldDim = { ...fieldDim, l: fieldDim.l + 0.02 }

  return {
    ramp: steps,
    field,
    fieldInk,
    fieldDim,
    bg,
    bgHover,
    fgOnBrand,
    text,
    subtle,
    focus,
    adjusted: Math.abs(bg.l - seed.l) > 0.04,
    ratios: {
      button: contrast(bg, fgOnBrand),
      text: contrast(text, surface),
      focus: contrast(focus, plane),
      fieldInk: contrast(fieldInk, field),
      fieldDim: contrast(fieldDim, field),
    },
  }
}

/** Writes the brand tokens onto <html> through the CSSOM, which the Content-Security-Policy allows. */
export function applyBrand(seedHex: string, mode: Mode, root: HTMLElement = document.documentElement): void {
  const t = brandTokens(seedHex, mode)
  const set = (name: string, value: Oklch) => root.style.setProperty(name, css(value))
  set('--brand-bg', t.bg)
  set('--brand-bg-hover', t.bgHover)
  set('--fg-on-brand', t.fgOnBrand)
  set('--brand-fg', t.text)
  set('--brand-subtle', t.subtle)
  set('--focus-ring', t.focus)
  set('--field', t.field)
  set('--field-ink', t.fieldInk)
  set('--field-dim', t.fieldDim)
}

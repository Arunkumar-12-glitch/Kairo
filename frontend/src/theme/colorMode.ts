import { type Mode, applyBrand, DEFAULT_SEED } from './brand'

export type ColorModePreference = 'system' | 'light' | 'dark'
const KEY = 'kairo.colorMode'
const media = () => window.matchMedia('(prefers-color-scheme: dark)')

export function colorModePreference(): ColorModePreference {
  const v = localStorage.getItem(KEY)
  return v === 'light' || v === 'dark' ? v : 'system'
}

export function resolvedMode(pref = colorModePreference()): Mode {
  return pref === 'system' ? (media().matches ? 'dark' : 'light') : pref
}

let seed = DEFAULT_SEED

/** Sets colour mode and brand on <html>. Call on start, on sign-in (tenant seed) and on preference change. */
export function applyTheme(nextSeed?: string): void {
  if (nextSeed) seed = nextSeed
  const mode = resolvedMode()
  document.documentElement.dataset.colorMode = mode
  applyBrand(seed, mode)
}

export function setColorModePreference(pref: ColorModePreference): void {
  if (pref === 'system') localStorage.removeItem(KEY)
  else localStorage.setItem(KEY, pref)
  applyTheme()
}

export function watchSystemColorMode(): () => void {
  const m = media()
  const onChange = () => colorModePreference() === 'system' && applyTheme()
  m.addEventListener('change', onChange)
  return () => m.removeEventListener('change', onChange)
}

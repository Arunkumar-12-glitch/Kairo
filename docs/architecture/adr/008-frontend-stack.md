# ADR-008: Frontend stack

**Status:** Accepted
**Date:** 2026-12-03
**Deciders:** Bukka, Vignesh

## Context
v1's SPA switched views with a `useState`, kept server state in ad-hoc hooks, had no URL per screen, hand-wrote API
types, and built controls from bare HTML elements. v2 has dozens of screens, an editor, admin forms and live data,
must be accessible (WCAG 2.2 AA), and must theme per tenant.

## Decision
| Concern | Choice | Version checked (2026-12-03) |
|---|---|---|
| Framework | React 19 + Vite | react 19.3.1 |
| Language | TypeScript 5.9 (not 7: the generator and tooling ecosystem still peers on 5.x) | — |
| Routing | TanStack Router, file-less code routes, typed search params for page variables | 1.170 |
| Server state | TanStack Query; SSE events invalidate queries | 5.108 |
| Accessible primitives | React Aria Components, wrapped in Kairo components (`ui/`) | 1.23 |
| Grid editor | react-grid-layout v2 + own keyboard mode and move/resize menu | 2.4 |
| API types | `openapi-typescript` generated from the backend OpenAPI; small typed fetch wrapper | 7.13 |
| Charts | Own SVG components on shared scales (one chart frame: title, legend, table view, states) | — |
| Styling | CSS with design tokens as custom properties (three tiers, OKLCH), CSS modules per component | — |
| Tests | Vitest for logic, Playwright for flows | — |

## Options Considered

### React Router 7 instead of TanStack Router
**Pros:** widespread. **Cons:** strongest typing only in framework mode; we need typed search params in an SPA.

### Radix / Base UI instead of React Aria
**Pros:** popular, lighter. **Cons:** React Aria has the deepest keyboard, focus and i18n behaviour and drag-and-drop
accessibility hooks, which the editor and tables need.

### A chart library (Recharts, ECharts) instead of own SVG
**Pros:** speed. **Cons:** our needs are a few chart types with strict styling, accessibility and a table view;
libraries fight the token system. Re-evaluate if block types grow beyond line, area, bar and sparkline.

### shadcn/ui
**Pros:** fast start. **Cons:** its look is the default look of thousands of apps; we need tenant theming on our
own token system.

## Consequences
- Easier: deep links to every screen and page state; consistent accessible controls; types never drift from the API.
- Harder: more upfront component work in `ui/`.
- Revisit: TypeScript 7 once the generator supports it.

## Action Items
1. [ ] Scaffold app shell, router, query client, token CSS, `ui/` primitives.
2. [ ] `npm run gen:api` and a CI drift check.

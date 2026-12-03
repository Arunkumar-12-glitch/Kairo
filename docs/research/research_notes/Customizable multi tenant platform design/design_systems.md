# Design Systems and UX Patterns for a Data-Dense, White-Label B2B Decision-Intelligence Platform

Research date: 2026-12-03. The dates of sources are given where the source showed one. A finding marked "secondary" comes from a blog or aggregator, not from the vendor.

## 1. Token architecture, density, light/dark and per-brand theming (Carbon, Atlassian, Primer, Polaris, Lightning, Fluent; Radix/Leonardo/OKLCH)

### Takeaway
All six systems use some version of a two-to-three-tier model: raw palette/primitive values feed semantic, role-based tokens, and only the values change between themes. Component-level tokens are thin or implicit in most of them. Per-tenant branding works best when the tenant supplies one seed colour, that colour is turned into a full ramp, and the ramp is mapped onto fixed semantic roles. Contrast must be checked against the theme backgrounds, and a safe fallback is needed when a seed fails. Fluent's "brand ramp to alias tokens" is the closest existing model to this.

### Cited Findings
**IBM Carbon**
- Carbon ships four themes: White (the default), Gray 10, Gray 90 and Gray 100. Tokens are role-based, and the page says they "never change across themes". Only the values assigned to them change. Example: `$text-primary` is Gray 100 in White and Gray 10 in g100, and `$background` is White in White and Gray 100 in g100 (page updated Aug 12, 2026). — [Carbon Themes](https://carbondesignsystem.com/elements/themes/overview/)
- Role tokens reference palette tokens. For example, `$interactive` maps to `$blue-60` in the default theme. Token categories are colour, spacing, typography and global (component-specific values such as border width). Teams customise by overriding some or all token values, or by adding custom tokens, through the Sass module's `with` configuration. — [Carbon Themes](https://carbondesignsystem.com/elements/themes/overview/)

**Atlassian Design System**
- Token names have up to three parts: foundation (color, elevation, space), property (border, background, shadow) and an optional modifier (role, emphasis, state). Examples are `color.icon.success` and `color.text`. — [Atlassian design tokens](https://atlassian.design/foundations/tokens/design-tokens)
- A theme is a set of token values. Atlassian supports light, dark and high-contrast modes, and says non-colour themes are possible: "cozy, comfortable, and compact" density, reduced motion and custom typography. Atlassian advises choosing tokens by meaning, not by matching a colour value, because matching on value breaks other themes. — [Atlassian design tokens](https://atlassian.design/foundations/tokens/design-tokens)

**GitHub Primer**
- Primer has two visible tiers. Base tokens hold raw scales (size, typography). Functional tokens apply them to a purpose (size, border, breakpoints, typography, colour themes). CSS variables use names like `--fgColor-default`. — [Primer primitives](https://primer.style/foundations/primitives/getting-started)
- Primer ships 9 colour themes: light, light high contrast, light colorblind, light tritanopia, dark, dark dimmed, dark high contrast, dark colorblind and dark tritanopia. Three attributes on `body` (or another high-level element) select them: `data-color-mode` (auto/light/dark, where auto follows the OS), `data-light-theme` and `data-dark-theme`. — [Primer primitives](https://primer.style/foundations/primitives/getting-started)

**Microsoft Fluent 2**
- Fluent has two layers. Global tokens hold context-agnostic raw values (hex codes). Alias tokens give those values semantic meaning. — [Fluent 2 design tokens](https://fluent2.microsoft.design/design-tokens)
- The brand ramp has 16 steps, from 10 to 160. Brand-80 is `#0f6cbd` in the default theme. Each alias token (for example `colorBrandBackground`) maps to a different ramp step in light and in dark. The Fluent UI React `create*Theme` functions take a custom brand ramp ("brand variants"). — [Fluent color tokens](https://fluent2.microsoft.design/color-tokens); [Fluent style reference](https://microsoft.github.io/fluentui-design-tokens/); [@fluentui/react-theme](https://www.npmjs.com/package/@fluentui/react-theme)
- Microsoft's Fluent token pipeline tool is deprecated, and teams are told to contact the Fluent token team instead. — [fluentui-token-pipeline](https://microsoft.github.io/fluentui-token-pipeline/naming.html)

**Salesforce Lightning (SLDS 2)**
- SLDS 2 themes do not support the old design tokens. They are replaced by "global styling hooks", which are CSS custom properties under the `--slds` namespace. The hooks work with both SLDS 1 and SLDS 2 themes. Salesforce advises giving an SLDS 1 fallback value whenever an SLDS 2 hook is used. SLDS Validator and SLDS Linter help with migration. — [Salesforce: Compare SLDS versions](https://developer.salesforce.com/docs/platform/lwc/guide/create-components-css-slds1-slds2.html); [Trailhead: Explore SLDS 2](https://trailhead.salesforce.com/content/learn/modules/salesforce-lightning-design-system-2-for-developers/explore-salesforce-lightning-design-system-2)
- SLDS 2 mentions density controls as a user personalisation preference, but the sources I found do not say how density is implemented. — [Trailhead: Explore SLDS 2](https://trailhead.salesforce.com/content/learn/modules/salesforce-lightning-design-system-2-for-developers/explore-salesforce-lightning-design-system-2)

**Shopify Polaris**
- Polaris v12 introduced primitive and semantic token layers. Tokens ship as `@shopify/polaris-tokens` (npm). — [Polaris v12](https://polaris.shopify.com/previous-releases/version-12)
- Polaris moved to unified web components in May 2025 (early access), and they became generally available with API version 2025-10. The README says the React repository stays available "for historical purposes" without updates. — [Shopify: Polaris unified and for the web](https://shopify.dev/blog/polaris-unified-and-for-the-web); [Polaris web components stable](https://shopify.dev/changelog/polaris-unified-web-components-are-now-stable); [Polaris README](https://raw.githubusercontent.com/Shopify/polaris/HEAD/README.md)

**Generating accessible brand ramps**
- Radix Colors use 12-step scales. Step 11 is designed for low-contrast text and step 12 for high-contrast text. Radix has an official custom palette tool that builds a full 12-step scale, with alpha variants and wide-gamut (P3) values, from an accent, a gray and a background colour. The contrast ratios "should be similar" to the built-in scales when the background is reasonable. Radix says its built-in scales are not meant to be customised and recommends adding brand scales alongside them. — [Radix custom palettes](https://www.radix-ui.com/colors/docs/overview/custom-palettes); [Radix composing a palette](https://www.radix-ui.com/colors/docs/palette-composition/composing-a-palette)
- Adobe Leonardo generates colours from a target contrast ratio against a shared background colour. It can generate whole themes and exports to JS parameters, CSS custom properties or design tokens (`@adobe/leonardo-contrast-colors`). — [adobe/leonardo GitHub](https://github.com/adobe/leonardo); [npm](https://npmjs.com/package/@adobe/leonardo-contrast-colors)
- The Leonardo author says Leonardo added OKLAB and OKLCH as interpolation spaces. This comes from the author's Medium post, so check the current package. — [Nate Baldwin, Medium](https://medium.com/@NateBaldwin/accessible-color-for-design-systems-just-got-easier-40e8420a8371)

### Inferences
- **Recommended tier model for the platform:** (1) Primitives: neutral ramps plus status ramps that the platform owns, and one brand ramp per tenant, all in OKLCH, about 12 steps in the Radix style. (2) Semantic tokens: `bg.surface`, `bg.brand.bold`, `text.default`, `text.onBrand`, `border.focus`, `status.danger.bg`, and so on, using Atlassian's foundation.property.modifier naming. (3) A small set of component tokens, only where a component really differs from the semantic layer. This follows Carbon's and Fluent's rule that role names stay fixed and only values change between themes.
- **Tenant branding:** let the tenant set only the brand/accent seed (and a logo). Do not let tenants override neutral, status or data-viz colours, because those carry meaning and accessibility guarantees. Build the brand ramp from the seed (Radix-style generator, Leonardo, or a custom OKLCH step generator). Then pick the step for `bg.brand.bold` by contrast, not by a fixed index: test white or near-black text on the candidate step for 4.5:1, and require 3:1 for the focus ring and borders against `bg.surface` (WCAG 1.4.3 and 1.4.11, section 4). If no step passes, or the seed is too light or too saturated, clamp its OKLCH lightness or chroma and warn the tenant admin in the theme editor.
- **Light/dark:** follow Fluent's approach. Map each alias to a different ramp step per mode, and expose modes through data attributes in the style of Primer (`data-color-mode`, `data-theme`, `data-density`, `data-tenant`). This lets tenant brand, colour mode and density combine freely.
- **Density:** treat density as its own theme axis, as Atlassian describes (compact, comfortable, cozy). Implement it by swapping space, size and row-height tokens, not by changing components.
- **Delivery:** SLDS 2's move to CSS custom properties, Primer's CSS variables and Fluent's runtime themes all support shipping tokens as CSS custom properties and injecting tenant values at runtime (for example a `<style>` block scoped to `[data-tenant=x]`). This avoids rebuilding the CSS for each tenant.

### Gaps
- I could not verify how Carbon and Primer implement density from their docs within the time available. Carbon has compact/short/tall data-table sizes and Primer has `size` props, but this comes from my own knowledge and is not cited here.
- I found no official multi-tenant theming guidance from any of the six vendors. Per-tenant brand theming is not documented as a first-class pattern anywhere.
- Fluent's current official replacement for the deprecated token pipeline is unknown.

## 2. Data-visualisation guidance (Carbon Charts, Atlassian, Polaris Viz)

### Takeaway
Use a fixed, ordered categorical palette that the platform owns and tenants cannot change. Cap visible categories at about 5–6 by grouping the rest into "Other". Use separate sequential, diverging and status palettes. Never encode meaning by colour alone. Carbon gives the most complete public guidance. Polaris Viz is archived, so it should not be a dependency.

### Cited Findings
- **Carbon:** the categorical palette is a fixed sequence of 14 colours, used in order, designed to "maximize contrast between neighboring colors". Four single-hue alternatives (purple, blue, cyan, teal) exist for predictable category counts. Sequential palettes have 10 steps per hue. The darkest step marks the largest value in light themes and the lightest step does so in dark themes. Two diverging palettes have 8 steps per side: red–cyan for hot/cold data and purple–teal for neutral data such as sales. They are the same in light and dark themes. The status palette is red for danger, orange for a serious warning, yellow for a warning and green for success. Gradients are discouraged and must not replace sequential palettes. — [Carbon data-viz color palettes](https://carbondesignsystem.com/data-visualization/color-palettes/)
- **Atlassian:** chart colour tokens exist so contrast requirements can be met. Atlassian recommends limiting a chart to 5–6 colours by grouping the remaining categories. Avoid using colour alone, and add shapes, line textures, patterns or direct labels. — [Atlassian data visualization color](https://atlassian.design/foundations/color/data-visualization-color)
- Atlassian Analytics uses interactive legends: clicking a series name toggles its visibility. — [Atlassian Analytics chart types](https://support.atlassian.com/analytics/docs/chart-types)
- **Polaris Viz:** the GitHub repo was archived on Jun 6, 2025 (date from a mirror, secondary). It was designed for accessibility: screen-reader interactions, highlighting a series, and colour-vision-deficiency support. Polaris's data-viz guidance page says it is "being reworked" for v12. — [polaris-viz mirror](https://gh.r-mj.com/Shopify/polaris-viz); [Polaris data visualizations](https://polaris.shopify.com/design/data-visualizations); [Shopify Engineering](https://shopify.engineering/react-library-consistent-data-visualization)

### Inferences
- Keep the data-viz palettes (categorical, sequential, diverging, status) out of tenant theming. Tenant brand colour can appear as the first series only if it passes a 3:1 check against the chart background and neighbouring series. Otherwise use the platform palette.
- Ship one standard chart-frame component that handles title, description, legend, an "as table" toggle, and the loading (skeleton), empty ("no data for this range" plus a change-filter action), error (message plus retry), and partial/stale-data states. Every dashboard widget then gets consistent states, and the table toggle covers the chart-alternative requirement in section 4.
- Status colours (danger/warning/success) should match the incident severity tokens so triage screens and charts use one visual vocabulary.

### Gaps
- I could not retrieve Atlassian's exact chart token names (for example `color.chart.categorical.*`) or the categorical count, because the page returned empty.
- I did not retrieve Carbon's chart-type selection guidance or its empty/loading/error guidance for charts.
- Fluent and Primer data-viz guidance was not researched.

## 3. Key B2B screen patterns (shell, tables, detail panels, admin, triage, dashboard editing)

### Takeaway
For incidents and problems, the strongest models are queue-based triage with a small, keyboard-driven set of terminal actions: Linear's accept/decline/duplicate/snooze and PagerDuty's acknowledge/snooze/merge/resolve. Grouping should be automatic, and manual merges should teach the grouping. For the dashboard editor, Grafana 12's dynamic dashboards (GA April 2026) are the current reference: a context-aware side pane, an outline tree, auto-grid layout, tabs and rows, and conditional visibility.

### Cited Findings
**Triage**
- **Linear triage:** issues from integrations and from people outside the team land in a triage inbox. The actions are Accept (moves the issue to the team's default status, the backlog or the current cycle), Decline (cancels it, with an optional comment the submitter sees), Duplicate (merge into an existing issue, only possible from the duplicate) and Snooze (hidden until a chosen time or new activity). Triage Intelligence suggests related or duplicate issues, which the user can accept or decline. Business/Enterprise plans add Triage Rules and Triage Responsibility. — [Linear triage docs](https://linear.app/docs/triage); [Linear routing guide](https://linear.app/enablement/guide/routing); [Triage Intelligence](https://linear.app/docs/triage-intelligence)
- In Linear's inbox, a reminder does not hide an item, but snooze does. Snoozed items come back when there is new activity. — [Linear inbox](https://linear.app/docs/inbox)
- **PagerDuty:** triggered incidents can be merged from the incidents list or from the incident detail "More" menu. The result is one incident with several alerts, and the source incident resolves with the reason "merged". Alerts have two states, triggered and resolved. Resolving every alert resolves the incident, and resolving the incident resolves its alerts. An incident can hold at most 1,000 alerts. — [PagerDuty edit incidents](https://support.pagerduty.com/docs/edit-incidents); [PagerDuty alerts](https://support.pagerduty.com/docs/alerts)
- PagerDuty can group alerts by time window ("time-based"). "Intelligent" grouping learns from manual merges and from alerts moved between incidents. Manual merge stays available alongside automatic grouping. Snooze, with fixed or custom durations, applies to acknowledged incidents, and reassigning an incident cancels its snooze. — [Time-based grouping](https://support.pagerduty.com/docs/time-based-alert-grouping); [Intelligent alert grouping](https://support.pagerduty.com/docs/intelligent-alert-grouping); [PagerDuty incidents](https://support.pagerduty.com/docs/incidents)

**Dashboard edit mode**
- **Grafana 12 dynamic dashboards** were experimental in May 2025, entered public preview in January 2026 and became GA, on by default, in April 2026. Features: a context-aware side pane that shows options for the selected panel, row or tab, with quick edits that don't need full panel-edit mode; a dashboard outline tree for dashboards with hundreds of panels; an auto-grid layout where the creator sets maximum columns or panel height; tabs and rows that can nest; and panels or rows that show or hide based on variable values or whether a panel has data. GA added variables and annotations to the sidebar, a new dashboard-creation page and better drag-and-drop. — [Grafana blog, May 2025](https://grafana.com/blog/2025/05/07/dynamic-dashboards-grafana-12/); [Public preview, Jan 2026](https://grafana.com/whats-new/2026-01-14-dynamic-dashboards-in-public-preview/); [GA, Apr 2026](https://grafana.com/whats-new/2026-04-08-dynamic-dashboards-is-now-generally-available/)
- Grafana schema v2 uses a Kubernetes-style kind/spec pattern. It separates common panel options from visualisation config, puts layout in its own kinds, and references data sources by type rather than UID for portability. Saving converts a dashboard to v2, and Grafana says this can't be rolled back on the backend. — [Grafana blog, May 2025](https://grafana.com/blog/2025/05/07/dynamic-dashboards-grafana-12/)

### Inferences
- **Triage flow for the platform:** a list of detected problems (queue) and a detail panel side by side. Each problem has a severity chip, a status (new, acknowledged, snoozed, resolved, dismissed) and an owner. Provide single-key shortcuts for acknowledge/accept, assign, snooze (with a duration menu), merge into another problem (pick the target from a dialog), dismiss with a reason, and resolve. Raw detections or alerts nest under a problem as children, using PagerDuty's alert/incident split, and the lifecycle rules propagate between parent and children. Record manual merges and dismissals as feedback for any automatic grouping or detection tuning.
- **Dashboard editor:** an explicit Edit mode with Save, Discard and an undo stack, plus a selection-driven right-side config pane and a left outline tree, as in Grafana. Store the layout in a declarative, versioned JSON schema that is separate from widget config and data queries, and reference data sources by type or logical name so dashboards can be templated across tenants.
- **Tables:** sticky header, column sort, a filter bar with saved views, row selection with a bulk-action bar that replaces the toolbar while rows are selected, a row-density setting tied to the density tokens, and a row click that opens a side detail panel rather than navigating away, which keeps the user's place in the list.
- **App shell:** a collapsible left nav grouped into sections (for example Monitor, Investigate, Dashboards, Admin), a top bar with tenant logo, global search/command palette, notifications inbox and account menu, and page headers with title, breadcrumbs, primary action and overflow menu. This matches Carbon UI Shell, Atlassian navigation and Primer PageHeader as I know them, but I have not cited those pages.
- **Admin:** a members table (invite, role, status, last active, bulk remove), a roles page with a permission matrix (resources × actions), and a branding page with a live preview and a contrast warning from section 1.

### Gaps
- Not researched within budget, so the items above are my own inference: Sentry issue triage (resolve/archive/merge), Datadog incident UI, Datadog/Notion/Power BI dashboard editors, and the vendor pages for app shell, page header, data table, empty states and notification centre in Carbon, Atlassian and Polaris.

## 4. Accessibility (WCAG 2.2 AA) for complex apps

### Takeaway
WCAG 2.2 became a W3C Recommendation on 12 Dec 2024 (current dated version). Three of its new AA criteria hit this product directly: Dragging Movements (the dashboard editor needs a non-drag way to move and resize), Focus Not Obscured (sticky headers, toolbars and drawers must not cover the focused element) and Target Size (dense tables and icon buttons). Contrast rules of 4.5:1 for text and 3:1 for UI and graphics apply to tenant brand colours and chart marks.

### Cited Findings
- WCAG 2.2 was published as a W3C Recommendation on 12 December 2024 (REC-WCAG22-20241212). It removes 4.1.1 Parsing. — [WCAG 2.2](https://www.w3.org/TR/WCAG22/)
- New AA criteria: 2.4.11 Focus Not Obscured (Minimum), meaning focus may not be entirely hidden by author content; 2.5.7 Dragging Movements, meaning a single-pointer alternative to dragging; 2.5.8 Target Size (Minimum); and 3.3.8 Accessible Authentication (Minimum). New A criteria: 3.2.6 Consistent Help and 3.3.7 Redundant Entry. New AAA criteria: 2.4.12, 2.4.13 Focus Appearance (3:1 indicator contrast and a minimum area) and 3.3.9. — [WCAG 2.2](https://www.w3.org/TR/WCAG22/)
- 1.4.3 requires 4.5:1 for text, and 3:1 for large text (18pt, or 14pt bold). 1.4.11 requires 3:1 for UI component boundaries and states, and for the parts of graphics needed to understand them. — [WCAG 2.2](https://www.w3.org/TR/WCAG22/)
- Avoid conveying meaning by colour alone in charts. Add shapes, textures, patterns or direct labels. — [Atlassian data-viz color](https://atlassian.design/foundations/color/data-visualization-color)

### Inferences
- Dashboard editor (2.5.7): each widget has a "Move/Resize" menu, or keyboard mode on a focused widget (arrow keys move it, Shift+arrows resize, Enter/Escape commit or cancel). There are also "Move to tab/row" actions in the config pane, and an outline tree that can be reordered with keyboard up/down buttons. Moves are announced through an `aria-live` region. React Aria's drag-and-drop hooks and dnd-kit both provide keyboard drag, but verify this.
- Focus management: return focus to the trigger when a dialog or drawer closes. Move focus to the detail panel's heading when it opens from a table row. After a bulk action removes rows, focus the next row or the table caption. Add `scroll-padding-top` equal to the sticky header height so focused rows are not hidden (2.4.11).
- Data tables: use real `<table>` semantics with `<th scope>`, plus `aria-sort` on sortable headers, a caption or `aria-label`, and selection checkboxes with labels such as "Select row X". Use the ARIA `grid` pattern only when cells are interactive and arrow-key navigation is needed.
- Charts: give each chart a text summary (title plus key takeaway) and a "view as table" toggle or data download. Do not depend on hover-only tooltips, so tooltip content must be reachable by keyboard focus on data points or through the table.
- Target size (2.5.8, 24×24 CSS px minimum, which comes from my knowledge of the spec and was not verified in the fetched text): compact density still needs 24px hit areas for icon buttons and checkboxes.
- The tenant theme editor should enforce 1.4.3 and 1.4.11 automatically (section 1).

### Gaps
- I did not re-read the full normative text of 2.5.7, 2.5.8 and 3.3.8 because of the fetch truncation. The 24px figure and the exceptions come from my own knowledge.
- I did not research the official ARIA APG grid/table pattern pages or any specific keyboard drag-and-drop library docs.

## 5. Headless React component libraries (Radix UI, React Aria, Ark UI, Base UI), status 2025–2026

### Takeaway
All four are viable. React Aria is the leader on accessibility and internationalisation, with deep hooks and drag-and-drop support. Base UI (from the Radix, MUI and Floating UI creators) reached 1.0 in December 2025 and is reportedly gaining momentum, including adoption by shadcn/ui. Radix Primitives remain the most widely used, but secondary sources report slower releases. Ark UI is the multi-framework option, built on Zag.js state machines. For a data-dense app with drag-and-drop dashboards, complex tables and i18n, React Aria, or Base UI for primitives plus React Aria hooks for the hard parts, is the safest choice. Check repo activity before deciding.

### Cited Findings
- Base UI v1.0.0 was released on 11 December 2025 and renamed the package from `@base-ui-components/react` (secondary). Several 2026 comparisons describe it as the actively developed successor to Radix's primitive layer. It is React-only. — [pkgpulse 2026 guide](https://www.pkgpulse.com/guides/base-ui-vs-radix-ui-vs-ark-ui-guide-for-headless-react-components-2026); [designrevision: Radix alternatives (2026)](https://designrevision.com/alternatives/radix-ui)
- Radix shipped a unified `radix-ui` package in 2025. Some sources report slower primitive releases (secondary). — [designrevision (2026)](https://designrevision.com/alternatives/radix-ui); [LogRocket comparison](https://blog.logrocket.com/headless-ui-alternatives-radix-primitives-react-aria-ark-ui)
- React Aria (Adobe) is described as having the deepest accessibility and i18n primitives, and as more verbose (hooks-first). Adobe's own products depend on it (secondary). — [Untitled UI: Base UI vs React Aria](https://www.untitledui.com/blog/base-ui-vs-react-aria); [LogRocket](https://blog.logrocket.com/headless-ui-alternatives-radix-primitives-react-aria-ark-ui)
- Ark UI is built on Zag.js state machines and supports React, Solid and Vue (secondary). — [LogRocket](https://blog.logrocket.com/headless-ui-alternatives-radix-primitives-react-aria-ark-ui)
- One source says Base UI has been shadcn/ui's default since July 2026. This is a single secondary source and I have not verified it. — [dev.to 2026 comparison](https://dev.to/jake_kim_bd3065a6816799db/shadcnui-vs-radix-ui-vs-base-ui-2026-the-complete-react-component-library-comparison-p0m)

### Inferences
- The platform's design system (tokens and CSS variables, section 1) should sit above whichever headless library is chosen, so the library can be swapped. Wrap primitives in the platform's own components and never expose library props directly.
- Data grids and charts are outside these libraries. Pair the chosen library with a headless table engine (for example TanStack Table) and a charting library, and theme them through the same semantic tokens.

### Gaps
- I could not fetch the official changelogs or GitHub activity for Radix, Base UI, React Aria and Ark UI (GreatFrontEnd returned HTTP 429). The release dates and the shadcn default claim are secondary and should be checked against base-ui.com, react-spectrum.adobe.com, radix-ui.com and ark-ui.com.

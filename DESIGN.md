# DESIGN.md — two themes, one component set

`<html data-theme="dark|light">`. **Obsidian dark is the default regardless of OS setting** (it is the product's identity); light is an explicit, remembered choice. A toggle in the top bar / auth screens switches it and the choice is remembered (`localStorage`, guarded). `/theme-init.js` applies it before first paint; it is an external file so the nginx CSP stays `script-src 'self'`. All colours are CSS variables in `frontend/src/styles.css`.

## Light — Warm Editorial Minimalism / Tactile Alabaster
Calm, authoritative, airy yet structured. References: Stripe, Mercury, Apple, Kinfolk.

| Token | Value | Use |
|---|---|---|
| `--bg` | `#faf9f6` | canvas (never sterile white) |
| `--surface` | `#ffffff` | cards: natural lift against the canvas |
| `--recessed` | `#f3f1ed` | inputs, chips, secondary containers |
| `--border` | `#e6e2da` | 1px hairlines, warm undertone |
| `--text` / `--muted` | `#18181b` / `#6b6863` | espresso charcoal / warm taupe |
| `--accent` | `#581c87` | primary CTAs, active states, focus |
| `--accent-tint` | `#f3e8ff` | active nav, hover wash, selected row |
| `--ok` `--warn` `--danger` | `#15803d` `#b45309` `#b91c1c` | data states (AA contrast on white) |

Depth: hairline + `0 2px 8px -2px rgba(24,24,27,.05), 0 1px 3px -1px rgba(24,24,27,.03)`. Space: 24px card padding, 12px radius, 42px table rows. Type: Instrument Serif headings · Inter UI · JetBrains Mono for IDs/dates/counts. Motion: `cubic-bezier(0.22, 1, 0.36, 1)`, hover darkens the border instead of changing colour.

## Dark — Cyber-Premium / Deep Obsidian Nocturne
High-contrast, precise, glowing focal points. References: Linear, Raycast, Vercel Dark, Obsidian.

| Token | Value | Use |
|---|---|---|
| `--bg` | `#000000` | pure obsidian, zero tint |
| `--surface` / `--surface-2` | `#09080e` / `#100e19` | purple-black panels / raised + hover |
| `--recessed` | `#050409` | inputs |
| `--border` / `--border-strong` | `#1e1b30` / `#342f57` | 1px edges carry the structure |
| `--text` / `--muted` | `#f6f4ff` / `#8e89ab` | lavender-tinted, never neutral grey |
| `--accent` / `--accent-text` | `#a855f7` / `#c9a0fb` | fills & focus / links & active labels |
| `--accent-tint` | `rgba(168,85,247,.15)` | ambient glow behind header / active panels |
| `--ok` `--warn` `--danger` | `#4ade80` `#fbbf24` `#f87171` | data states |

Depth: borders + a 1px inner top highlight; the primary button alone carries a purple glow. Space: dense — 6px radius, 34px controls, 36px rows. Type: Inter 700 tracking-tight headings · JetBrains Mono data. Motion: `cubic-bezier(0.16, 1, 0.3, 1)`.

## Shared rules
Primary CTA = solid plum with white text (light) / solid orchid `#a855f7` with obsidian text (dark). Status and data are always mono. Interactive focus always shows a 2px accent outline. Motion is disabled under `prefers-reduced-motion`.

## Login entrance (the one authored motion moment)
Card resolves from `opacity 0 / translateY 18px / blur 8px` over 0.95s; its children stagger in 70ms apart (`cubic-bezier(0.16,1,0.3,1)`); a purple radial glow and a masked dot grid fade up behind it. Content is fully visible if animation is unavailable; reduced-motion collapses all durations.

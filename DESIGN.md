# DESIGN.md — two themes, one component set

`<html data-theme="dark|light">`. Default follows the OS (`prefers-color-scheme`); a toggle in the top bar / auth screens switches it and the choice is remembered (`localStorage`, guarded). `/theme-init.js` applies it before first paint; it is an external file so the nginx CSP stays `script-src 'self'`. All colours are CSS variables in `frontend/src/styles.css`.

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
| `--bg` | `#000000` | pure obsidian |
| `--surface` | `#0a0a0c` | cards, tables |
| `--border` | `#1a1a24` | 1px borders replace shadows |
| `--text` / `--muted` | `#f8fafc` / `#64748b` | |
| `--accent` | `#a855f7` | focus, active, CTA text |
| `--accent-tint` | `rgba(168,85,247,.15)` | ambient glow behind header / active panels |
| `--ok` `--warn` `--danger` | `#4ade80` `#fbbf24` `#f87171` | data states |

Depth: borders only. Space: dense — 8px radius, 34px rows, compact padding. Type: Inter 700 tracking-tight headings · JetBrains Mono data. Motion: `cubic-bezier(0.16, 1, 0.3, 1)`.

## Shared rules
Primary CTA = solid plum with white text (light) / glow-tinted with purple text (dark). Status and data are always mono. Interactive focus always shows a 2px accent outline. Motion is disabled under `prefers-reduced-motion`.

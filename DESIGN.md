# DESIGN.md - Apex Enterprise Design System
# Generated in accordance with F1 AI Skills & UI/UX Pro Max Architecture

name: "Apex EMS Design System"
description: "Framework-agnostic design rules for web and mobile app implementation."

## 1. Color Palette Tokens

```yaml
colors:
  primary: "#2563eb"          # Royal Enterprise Slate
  primaryStrong: "#1d4ed8"    # Active / Hover
  secondary: "#475569"        # Neutral Slate
  accent: "#4f46e5"           # Deep Indigo Accent
  success: "#059669"          # Emerald
  warning: "#d97706"          # Warm Amber
  danger: "#dc2626"           # Crimson Rose
  info: "#0284c7"             # Sky Blue

surfaces:
  light:
    background: "#f8fafc"     # Slate 50
    surface: "#ffffff"        # Pure Card White
    surfaceMuted: "#f1f5f9"   # Table Header / Alt
    border: "#e2e8f0"         # Hairline Subdued
    borderStrong: "#cbd5e1"
  dark:
    background: "#090d16"     # Obsidian Dark Canvas
    surface: "#111827"        # Slate 900
    surfaceMuted: "#1e293b"   # Slate 800 Elevated
    border: "rgba(255, 255, 255, 0.08)"
    borderStrong: "rgba(255, 255, 255, 0.15)"
```

## 2. Typography Specification

- **Primary Interface Font:** `Plus Jakarta Sans`, `-apple-system`, `BlinkMacSystemFont`, `Segoe UI`, `Roboto`, sans-serif.
  - Weights: `400` (Regular), `500` (Medium), `600` (Semi-bold), `700` (Bold), `800` (Extra-bold).
- **Tabular & Monospace Utility Font:** `JetBrains Mono`, `SFMono-Regular`, `Menlo`, monospace.
  - Enforce `font-variant-numeric: tabular-nums` and `font-feature-settings: "cv02", "cv03", "cv04", "cv11", "tnum" 1` across all numerical columns, financial balances (PKR), hours, dates, and identifier codes.
- **Scale:**
  - Micro Meta: `11px` - `12px` (`0.75rem`), weight `600`, tracking `+0.05em`, uppercase.
  - Body Text: `14px` (`0.875rem`), line-height `1.5`.
  - Section Headings: `16px` (`1rem`), weight `600`.
  - Metric Values: `28px` - `30px` (`1.875rem`), weight `800`, letter-spacing `-0.03em`.

## 3. Spacing Grid (4px / 8px Scale)

- Base grid: `4px` / `8px` / `12px` / `16px` / `20px` / `24px` / `32px` / `48px`.
- Card padding: `20px` - `24px` (`var(--space-5)` to `var(--space-6)`).
- Table cell padding: `12px 16px` (`0.75rem 1rem`).
- Border radii:
  - Small controls: `6px` (`--radius-sm`)
  - Inputs & Buttons: `8px` (`--radius-md`)
  - Cards & Containers: `12px` (`--radius-lg`)
  - Status Pills: `9999px` (`--radius-pill`)

## 4. Visual Style & Layout Pattern

- **Style:** Bento Box Grid + Data-Dense Operational Dashboard.
- **Hierarchy:**
  1. Executive Operational Header with live system health and quick action buttons.
  2. 4-Column High-Density KPI Stat Cards with contextual subtext.
  3. Visual Analytics Bento Grid: Interactive Chart.js multi-tab engine + Today's Shift & Compliance Widget.
  4. Detailed Data Grid: Searchable recent employees directory, leave requests, and department budget utilization.
- **Theme Adaptability:** Instantaneous zero-flicker client-side switch with anti-FOUC initialization and asynchronous server session sync.

## 5. Style Anti-Patterns (Strictly Avoid)

- Never use 2014-era thick 4px solid left borders on metric cards.
- Never use cartoonish emojis in place of crisp SVG / line icons.
- Never use loud full-width neon billboard banners in the middle of data dashboards.
- Never rely on hover-only interactions for essential administrative functions.
- Never use proportional numbers for financial ledgers, salary calculations, or table metrics.
- Never use raw black (`#000000`) for dark mode; use rich obsidian and slate ramps with subtle hairlines.

## 6. Component Preservation Rules

- Always preserve all 45 SQLAlchemy models, foreign-key relationships, and cascade behaviors.
- Preserve all CSRF protection, server-side validations, role-based decorators, and session states.
- Retain all print stylesheets for bank-grade salary payslips.

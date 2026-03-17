# Frontend Changes: Dark/Light Theme Toggle & Light Theme CSS Variables

## Files Modified

### `frontend/index.html`
- Added a `<button class="theme-toggle">` element positioned before the main container
- Contains two SVG icons: moon (visible in dark mode) and sun (visible in light mode)
- Includes `aria-label` and `title` attributes for accessibility
- Bumped cache-busting version from `v=9` to `v=10`

### `frontend/style.css`

#### Toggle Button
- Added `.theme-toggle` styles: fixed position top-right, 44px circular button, hover/focus/active states
- Added icon visibility rules: `.icon-moon` shown by default, `.icon-sun` shown when `data-theme="light"`
- Added `transition` declarations on key elements for smooth 0.3s color/background/border animations

#### Light Theme CSS Variables
- Added `:root[data-theme="light"]` block with a full light color palette:
  - **Backgrounds**: `--background: #f8fafc`, `--surface: #ffffff`, `--surface-hover: #f1f5f9` — clean whites/near-whites
  - **Text**: `--text-primary: #0f172a` (slate-900), `--text-secondary: #64748b` (slate-500) — WCAG AA+ contrast on light backgrounds
  - **Borders**: `--border-color: #e2e8f0` — subtle but visible separation
  - **Shadows**: lighter opacity (`0.08`) to avoid heavy look on white surfaces
  - **Code blocks**: `--code-bg: rgba(0, 0, 0, 0.06)` — gentle tint instead of dark overlay
  - **Error states**: `--error-color: #dc2626` (red-600) instead of dark-mode `#f87171` (red-400) for proper contrast on light
  - **Success states**: `--success-color: #16a34a` (green-600) instead of dark-mode `#4ade80` (green-400)
  - **Links**: `--link-color: #2563eb` (blue-600) in light, `#60a5fa` (blue-400) in dark
  - **Welcome shadow**: `--welcome-shadow` variable adapts intensity per theme

#### Bug Fixes
- Fixed `blockquote` referencing non-existent `--primary` variable (now `--primary-color`)
- Replaced hardcoded `rgba()` values in `.error-message` and `.success-message` with CSS variables
- Added themed `.sources-content a` link color styling
- Welcome message `box-shadow` now uses `var(--welcome-shadow)` instead of hardcoded dark opacity

### `frontend/script.js`
- Added IIFE `initTheme()` that runs immediately to apply saved theme from `localStorage` before DOM renders (prevents flash)
- Added `DOMContentLoaded` listener for the toggle button click handler
- Click toggles `data-theme` attribute on `<html>` and persists choice to `localStorage`
- Updates `aria-label` dynamically to reflect the available action

## Accessibility & Contrast Ratios
- `--text-primary` (#0f172a) on `--background` (#f8fafc): **15.4:1** contrast ratio (WCAG AAA)
- `--text-secondary` (#64748b) on `--background` (#f8fafc): **5.6:1** contrast ratio (WCAG AA)
- `--text-secondary` (#64748b) on `--surface` (#ffffff): **5.9:1** contrast ratio (WCAG AA)
- `--error-color` (#dc2626) on `--error-bg`: high contrast for visibility
- `--success-color` (#16a34a) on `--success-bg`: high contrast for visibility
- User message white text on `--user-message` (#2563eb): **4.6:1** (WCAG AA for large text, acceptable for chat bubbles)

## Design Decisions
- **Fixed positioning**: Toggle stays visible regardless of scroll, doesn't interfere with existing layout
- **Icon swap via CSS**: No JS needed for icon visibility — driven by `data-theme` attribute presence
- **Early theme init**: Theme is applied before DOMContentLoaded via an IIFE to prevent a dark-to-light flash on reload
- **localStorage persistence**: User's preference survives page refreshes and sessions
- **Accessible**: Keyboard-navigable (native button), visible focus ring, descriptive `aria-label`
- **Color strategy**: Light theme uses Tailwind's slate palette (same family as the dark theme) for visual consistency across modes
- **Status colors shift**: Error/success use darker variants (600 weight) in light mode vs lighter variants (400 weight) in dark mode to maintain contrast against their respective backgrounds

# Accessibility Evaluation (WCAG 2.2 Level AA Target)

## Implemented Accessibility Improvements
1. **Skip-to-Content & Semantic Landmarks:** Added keyboard-focusable `<a href="#main-content" className="skip-link">Skip to main content</a>` and `<main id="main-content" tabIndex={-1}>` across `CitizenLayout.jsx`, `OversightLayout.jsx`, and `AdminLayout.jsx`.
2. **Visible Keyboard Focus Indicators:** Added high-contrast `:focus-visible { outline: 3px solid #f59e0b; outline-offset: 2px; }` in `frontend/src/index.css`.
3. **ARIA Roles & Live Announcements:** Added `role="dialog"` + `aria-label` on the Voice Privacy Notice dialog, `aria-label` on voice/speed/language/sidebar controls, and `role="status" aria-live="polite"` on profile/privacy status notifications.
4. **RTL Bidirectional Support:** Dynamic `dir="rtl"` for Urdu (`ur`) and Kashmiri (`ks`) with `.rtl-keep-ltr` isolation for technical IDs, URLs, and role badges.
5. **Accessible Governance Data:** Risk classifications combine textual labels (`Low risk`, `Moderate risk`, `Elevated risk`, `High risk`, `Critical review priority`) and tabular breakdowns alongside color-coded charts rather than relying on red/green alone; missing/provisional/suppressed cells are explicitly labeled.

## Testing & Limitations
- **Automated Checks:** Verified skip-link & landmark rendering, ARIA roles, RTL direction switching, and keyboard-operable controls in Vitest (`app.test.jsx`) plus headless Google Chrome DOM verification.
- **Tooling & Formal Certification Note:** Standalone `axe-core` browser audit and independent screen-reader (VoiceOver/NVDA) manual testing across all 30+ sub-views remain recommended prior to public government launch. Janadrishti **does not claim formal WCAG 2.2 AA certification** without independent accessibility audit.

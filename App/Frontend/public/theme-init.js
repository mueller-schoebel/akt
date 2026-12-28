/*
 * Render-blocking theme bootstrap (AT-292). Runs before first paint so the
 * page never flashes the wrong theme. It is an external file (not inline)
 * because the CSP is `script-src 'self'`.
 * Keep in sync with src/shared/context/ThemeContext/themeMode.ts (storage key,
 * valid modes, media query) and src/shared/styles/tokens (the `primary`
 * values used as theme-color); themeInit.test.ts guards the parity.
 */
;(function () {
  var mode = 'system'
  try {
    var stored = window.localStorage.getItem('theme-mode')
    if (stored === 'light' || stored === 'dark') mode = stored
  } catch {
    /* storage blocked: fall back to the OS preference */
  }
  var dark =
    mode === 'dark' ||
    (mode === 'system' &&
      typeof window.matchMedia === 'function' &&
      window.matchMedia('(prefers-color-scheme: dark)').matches)
  document.documentElement.setAttribute('data-theme', dark ? 'dark' : 'light')
  // theme-color (browser/PWA chrome) = header colour of the resolved theme
  // (colors.primary / darkColors.primary). ThemeProvider keeps it updated later.
  var meta = document.querySelector('meta[name="theme-color"]')
  if (!meta) {
    meta = document.createElement('meta')
    meta.setAttribute('name', 'theme-color')
    document.head.appendChild(meta)
  }
  meta.setAttribute('content', dark ? '#1B2F44' : '#223A52')
})()

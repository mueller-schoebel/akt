import { defineConfig, configDefaults } from 'vitest/config'
import react from '@vitejs/plugin-react'
import { VitePWA } from 'vite-plugin-pwa'
import { loadEnv } from 'vite'

// https://vitejs.dev/config/
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, __dirname, '')

  const serverPort = Number(env.VITE_DEV_SERVER_PORT || '5174')
  const serverHost = env.VITE_DEV_SERVER_HOST || '0.0.0.0'
  const proxyTarget = env.VITE_DEV_PROXY_TARGET || 'http://backend:5000'

  return {
    base: mode === 'production' ? '/kunde/' : '/',
    plugins: [
      react(),
      VitePWA({
        registerType: 'autoUpdate',
        // injectManifest (HAP-27): the default generateSW strategy only
        // emits a precache-only Workbox service worker with no hook for
        // custom event handlers — push notifications need a `push` and
        // `pushsubscriptionchange` listener, so we author the worker
        // ourselves and let the plugin inject the precache manifest into it.
        strategies: 'injectManifest',
        srcDir: 'src',
        filename: 'sw.ts',
        injectManifest: {
          // Workbox's default globPatterns cover js/css/html/ico/png/svg but
          // NOT woff2, so the self-hosted Fraunces/Barlow files would be
          // fetched over the network on every cold start and be missing
          // entirely offline — the app would fall back to a system serif
          // mid-December with no connection. Verified by inspecting
          // `dist/sw.js`'s manifest before/after.
          globPatterns: ['**/*.{js,css,html,ico,png,svg,webmanifest,woff2}'],
        },
        // Registers the built worker in dev too (generateSW does this by
        // default; injectManifest needs it spelled out), so
        // navigator.serviceWorker.ready actually resolves locally instead
        // of hanging forever on `npm run dev`.
        devOptions: {
          enabled: true,
          type: 'module',
        },
        manifest: {
          name: 'AdventskalenderTombola Kunden App',
          short_name: 'Kunden App',
          start_url: '/kunde/',
          scope: '/kunde/',
          display: 'standalone',
          theme_color: '#14453C',
          background_color: '#FAF6EE',
          icons: [
            {
              // ?v= bumped with the icon so an installed PWA refetches it
              src: 'pwa-icon.svg?v=3',
              sizes: 'any',
              type: 'image/svg+xml',
            },
          ],
        },
      }),
    ],
    test: {
      globals: true,
      environment: 'jsdom',
      setupFiles: './src/tests/setup.ts',
      css: true,
      // '**/e2e/**/*' excludes Playwright specs (src/screens/*/e2e/*.spec.ts)
      // from Vitest — their test.describe() isn't valid under Vitest's
      // runner. Mirrors App/Frontend/vite.config.ts's exclude list.
      exclude: [...configDefaults.exclude, '**/e2e/**/*'],
    },
    server: {
      port: serverPort,
      host: serverHost,
      proxy: {
        '/api': {
          target: proxyTarget,
          changeOrigin: true,
          secure: false,
        },
      },
    },
    // `vite preview` (used by the E2E suite to serve a real production
    // build instead of paying the dev server's on-demand compile cost per
    // route) reads its own `preview.proxy`, not `server.proxy` — mirror it
    // here so /api still reaches the E2E backend.
    preview: {
      port: serverPort,
      host: serverHost,
      proxy: {
        '/api': {
          target: proxyTarget,
          changeOrigin: true,
          secure: false,
        },
      },
    },
  }
})

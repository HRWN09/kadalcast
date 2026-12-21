// Workbox (Google's service-worker toolkit) config for KadalCast Lite. Run from the repo root:
//   npx workbox generateSW src/kadalcast/web/workbox-config.cjs
module.exports = {
  globDirectory: process.env.KC_SITE_DIR || 'site/',
  // App shell is precached (versioned by content hash) -> opens instantly and fully offline after one visit.
  // Only the small things are precached: the root page (which routes to Lite when offline) and the Lite shell.
  // The WebGL bundle is cached at runtime on capable devices only, so budget phones never download it.
  globPatterns: ['index.html', 'lite/index.html', 'lite/app.js', 'lite/manifest.webmanifest', 'lite/icons/*.png'],
  swDest: (process.env.KC_SITE_DIR || 'site') + '/sw.js',
  inlineWorkboxRuntime: true, // single file, no CDN
  mode: 'production',
  sourcemap: false,
  cleanupOutdatedCaches: true,
  skipWaiting: true,
  clientsClaim: true,
  ignoreURLParametersMatching: [/^v$/],
  runtimeCaching: [
    {
      // The daily forecast: try the network, but give up after 4 s on a bad link and use the cached copy.
      urlPattern: ({ url }) => url.pathname.endsWith('/data.json') || /\/data\/[a-z]+\.json$/.test(url.pathname),
      handler: 'NetworkFirst',
      options: { cacheName: 'kc-data', networkTimeoutSeconds: 4, expiration: { maxEntries: 4 } },
    },
    {
      // hashed Vite bundles and self-hosted fonts never change: cache-first
      urlPattern: ({ url }) => url.pathname.includes('/assets/'),
      handler: 'CacheFirst',
      options: { cacheName: 'kc-assets', expiration: { maxEntries: 60, maxAgeSeconds: 30 * 86400 } },
    },
    {
      urlPattern: ({ url }) => /\.(png|webp|jpg)$/.test(url.pathname),
      handler: 'StaleWhileRevalidate',
      options: { cacheName: 'kc-img', expiration: { maxEntries: 24, maxAgeSeconds: 7 * 86400 } },
    },
    {
      urlPattern: ({ url }) => url.pathname.endsWith('/details.html'),
      handler: 'NetworkFirst',
      options: { cacheName: 'kc-pages', networkTimeoutSeconds: 4 },
    },
  ],
};

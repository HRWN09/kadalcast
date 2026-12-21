/* Minimal service worker used only when Node/Workbox is unavailable at build time. */
var SHELL = 'kc-shell-__REV__';
var FILES = ['./', 'index.html', 'lite/', 'lite/index.html', 'lite/app.js', 'lite/manifest.webmanifest', 'lite/icons/icon-192.png', 'lite/icons/icon-512.png'];
self.addEventListener('install', function (e) { self.skipWaiting(); e.waitUntil(caches.open(SHELL).then(function (c) { return c.addAll(FILES); })); });
self.addEventListener('activate', function (e) {
  e.waitUntil(caches.keys().then(function (ks) { return Promise.all(ks.filter(function (k) { return k.indexOf('kc-shell-') === 0 && k !== SHELL; }).map(function (k) { return caches.delete(k); })); }).then(function () { return self.clients.claim(); }));
});
self.addEventListener('fetch', function (e) {
  var url = new URL(e.request.url);
  if (url.pathname.slice(-10) === '/data.json' || /\/data\/[a-z]+\.json$/.test(url.pathname)) {
    e.respondWith(new Promise(function (resolve) {
      var done = false;
      var timer = setTimeout(function () { caches.match(e.request, { ignoreSearch: true }).then(function (r) { if (r && !done) { done = true; resolve(r); } }); }, 4000);
      fetch(e.request).then(function (r) { var copy = r.clone(); caches.open('kc-data').then(function (c) { c.put(e.request.url.split('?')[0], copy); }); if (!done) { done = true; clearTimeout(timer); resolve(r); } })
        .catch(function () { caches.match(e.request, { ignoreSearch: true }).then(function (r) { if (!done) { done = true; resolve(r || Response.error()); } }); });
    }));
    return;
  }
  e.respondWith(caches.match(e.request, { ignoreSearch: true }).then(function (r) { return r || fetch(e.request); }));
});

/* AiSSAY Ring — service worker. Caches the shell so the icon on a home
   screen opens at once; the log itself is never cached: every /state,
   /inbox, /history, /access, /answered, /optin call goes to ring.py. */
var SHELL = 'aissay-ring-shell-v1';
self.addEventListener('install', function (e) {
  e.waitUntil(caches.open(SHELL).then(function (c) { return c.addAll(['/', '/icon.svg', '/manifest.webmanifest']); }).then(function () { return self.skipWaiting(); }));
});
self.addEventListener('activate', function (e) { e.waitUntil(self.clients.claim()); });
self.addEventListener('fetch', function (e) {
  var url = new URL(e.request.url);
  if (e.request.method !== 'GET' || !['/', '/icon.svg', '/manifest.webmanifest'].includes(url.pathname)) { return; }
  e.respondWith(fetch(e.request).then(function (r) { var copy = r.clone(); caches.open(SHELL).then(function (c) { c.put(e.request, copy); }); return r; })
    .catch(function () { return caches.match(e.request); }));
});

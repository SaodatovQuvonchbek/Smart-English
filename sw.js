const CACHE_NAME = 'smart-english-shell-v5';
const APP_SHELL = ['./', './index.html', './styles.css', './management.css', './api-ui.css', './ux-refresh.css', './api-client.js', './app.js', './manifest.webmanifest'];
const SHELL_PATHS = new Set(APP_SHELL.map(path => new URL(path, self.location.href).pathname));
const PRIVATE_PREFIXES = ['/api/', '/admin/', '/health/', '/media/', '/static/'];

self.addEventListener('install', event => {
  event.waitUntil(caches.open(CACHE_NAME).then(cache => cache.addAll(APP_SHELL)));
  self.skipWaiting();
});
self.addEventListener('activate', event => {
  event.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(key => key !== CACHE_NAME).map(key => caches.delete(key)))));
  self.clients.claim();
});
self.addEventListener('fetch', event => {
  const request = event.request;
  if (request.method !== 'GET') return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin || PRIVATE_PREFIXES.some(prefix => url.pathname.startsWith(prefix))) return;
  const isShellAsset = SHELL_PATHS.has(url.pathname);
  if (!isShellAsset && request.mode !== 'navigate') return;

  // Cache only static app-shell documents/assets. Never cache authenticated API or media responses.
  event.respondWith(caches.match(request).then(cached => cached || fetch(request).then(response => {
    if (response.ok && isShellAsset) {
      const copy = response.clone();
      caches.open(CACHE_NAME).then(cache => cache.put(request, copy));
    }
    return response;
  }).catch(() => request.mode === 'navigate' ? caches.match('./index.html') : Response.error())));
});

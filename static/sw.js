const CACHE_NAME = 'capybara-beta-shell-v35';
const APP_SHELL = [
  '/static/manifest.webmanifest',
  '/static/capybara-icon.svg',
  '/static/capybara-custom.css?v=beta35',
  '/static/capybara-beta.css?v=beta35',
  '/static/capybara-beta.js?v=beta35',
  '/static/capybara-puzzles.js?v=beta35',
  '/static/capybara-gambits.js?v=beta35',
  '/static/capybara-studies.js?v=beta35',
  '/static/icons/icon-192.png',
  '/static/icons/icon-512.png',
  ...['wK','wQ','wR','wB','wN','wP','bK','bQ','bR','bB','bN','bP']
    .map(piece => `/static/pieces/${piece}.svg`),
  ...['emerald','ice','sunset','wood','candy','neon','pixel','gold','capy','meme','galaxy','magma','prism']
    .flatMap(skin => [`/static/skins/${skin}/wN.svg`, `/static/skins/${skin}/bQ.svg`])
];

self.addEventListener('install', event => {
  self.skipWaiting();
  event.waitUntil(
    caches.open(CACHE_NAME).then(cache => Promise.allSettled(APP_SHELL.map(u => cache.add(u))))
  );
});

self.addEventListener('activate', event => {
  event.waitUntil(
    caches.keys().then(keys => Promise.all(
      keys.filter(key => key !== CACHE_NAME).map(key => caches.delete(key))
    ))
  );
  self.clients.claim();
});

self.addEventListener('fetch', event => {
  const request = event.request;
  if (request.method !== 'GET') return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  if (request.mode === 'navigate') {
    event.respondWith(
      fetch(request)
        .then(response => {
          if (response.ok) {
            // O HTML traz o token CSRF da sessão: a cópia guardada no aparelho recebe o token vazio.
            response.clone().text().then(html => {
              const safe = html.replace(/(<meta name="csrf-token" content=")[^"]*(")/, '$1$2');
              const headers = new Headers(response.headers);
              headers.delete('content-length');
              headers.delete('content-encoding');
              const copy = new Response(safe, { status: response.status, statusText: response.statusText, headers });
              return caches.open(CACHE_NAME).then(cache => cache.put('/', copy));
            }).catch(() => {});
          }
          return response;
        })
        .catch(async () => (await caches.match('/')) || Response.error())
    );
    return;
  }

  if (url.pathname.startsWith('/static/')) {
    event.respondWith(
      caches.match(request, { ignoreSearch: false }).then(cached => {
        const network = fetch(request).then(response => {
          if (response.ok) {
            const copy = response.clone();
            caches.open(CACHE_NAME).then(cache => cache.put(request, copy)).catch(() => {});
          }
          return response;
        }).catch(() => cached);
        return cached || network;
      })
    );
  }
});

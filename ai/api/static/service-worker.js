const CACHE_NAME = "security-ai-shell-v16";
const APP_SHELL = [
  "/dashboard",
  "/manifest.webmanifest",
  "/app-icon.svg"
];

self.addEventListener("install", event => {
  event.waitUntil(
    caches.open(CACHE_NAME).then(cache => cache.addAll(APP_SHELL))
  );
  self.skipWaiting();
});

self.addEventListener("activate", event => {
  event.waitUntil(
    caches.keys().then(keys => Promise.all(
      keys
        .filter(key => key !== CACHE_NAME)
        .map(key => caches.delete(key))
    ))
  );
  self.clients.claim();
});

self.addEventListener("fetch", event => {
  const request = event.request;
  const url = new URL(request.url);

  if (request.method !== "GET" || url.origin !== self.location.origin) {
    return;
  }

  const dynamicPrefixes = [
    "/video_feed",
    "/state",
    "/health",
    "/ready",
    "/metrics",
    "/auth",
    "/admin",
    "/cameras",
    "/notifications",
    "/ws",
    "/alerts",
    "/analytics",
    "/reports",
    "/assistant",
    "/snapshots",
    "/recordings"
  ];

  if (dynamicPrefixes.some(prefix => url.pathname.startsWith(prefix))) {
    event.respondWith(fetch(request));
    return;
  }

  if (request.mode === "navigate") {
    event.respondWith(
      fetch(request)
        .then(response => {
          const copy = response.clone();
          caches.open(CACHE_NAME).then(cache => cache.put(request, copy));
          return response;
        })
        .catch(() => caches.match("/dashboard"))
    );
    return;
  }

  event.respondWith(
    caches.match(request).then(cached => cached || fetch(request))
  );
});

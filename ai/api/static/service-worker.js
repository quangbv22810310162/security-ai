const CACHE_NAME = "security-ai-shell-v27";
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
    "/push",
    "/ws",
    "/alerts",
    "/analytics",
    "/reports",
    "/assistant",
    "/snapshots",
    "/recordings",
    "/media"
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

function showSecurityNotification(data = {}) {
  const title = data.title || "AI AN NINH";
  const options = {
    body: data.body || "Có cảnh báo an ninh mới.",
    icon: data.icon || "/app-icon.svg",
    badge: "/app-icon.svg",
    data: {
      url: data.url || "/dashboard"
    },
    vibrate: [200, 100, 200]
  };

  if (data.tag) {
    options.tag = data.tag;
    options.renotify = true;
  }

  return self.registration.showNotification(title, options);
}

self.addEventListener("notificationclick", event => {
  event.notification.close();
  let targetUrl = "/dashboard";

  try {
    const requestedUrl = new URL(
      event.notification.data?.url || targetUrl,
      self.location.origin
    );

    if (requestedUrl.origin === self.location.origin) {
      targetUrl = requestedUrl.href;
    }
  } catch (error) {
    targetUrl = "/dashboard";
  }

  event.waitUntil(
    self.clients.matchAll({ type: "window", includeUncontrolled: true })
      .then(async clients => {
        const dashboardClient = clients.find(client => {
          const clientUrl = new URL(client.url);
          return clientUrl.origin === self.location.origin;
        });

        if (dashboardClient) {
          if ("navigate" in dashboardClient) {
            await dashboardClient.navigate(targetUrl);
          }
          return dashboardClient.focus();
        }

        return self.clients.openWindow(targetUrl);
      })
  );
});

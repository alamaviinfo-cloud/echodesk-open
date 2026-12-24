/*
 * EchoDesk service worker (hand-written, no build step).
 *
 * Page loads go to the network first; only when the network fails is the cached offline page shown. API calls
 * (/api/*, even when opened as a page), scripts, images and hot reload are never touched and never cached: forms filled
 * in offline live in the app's own queue (app/utils/offlineQueue.ts), not here.
 *
 * Bump VERSION when offline.html changes so phones fetch the new copy.
 */
const VERSION = "v1";
const CACHE = `echodesk-offline-${VERSION}`;
const OFFLINE_URL = "/offline.html";

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(CACHE)
      .then((cache) => cache.add(new Request(OFFLINE_URL, { cache: "reload" })))
      .then(() => self.skipWaiting()),
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    (async () => {
      const names = await caches.keys();
      await Promise.all(names.filter((name) => name.startsWith("echodesk-offline-") && name !== CACHE).map((name) => caches.delete(name)));
      if (self.registration.navigationPreload) await self.registration.navigationPreload.enable();
      await self.clients.claim();
    })(),
  );
});

self.addEventListener("fetch", (event) => {
  if (event.request.mode !== "navigate") return;
  // The same-origin API (sign-in, refresh cookie, file downloads) always goes straight to the network.
  if (new URL(event.request.url).pathname.startsWith("/api/")) return;
  event.respondWith(pageOrOfflineFallback(event));
});

async function pageOrOfflineFallback(event) {
  try {
    const preloaded = await event.preloadResponse;
    return preloaded || (await fetch(event.request));
  } catch {
    const cache = await caches.open(CACHE);
    return (await cache.match(OFFLINE_URL)) || Response.error();
  }
}

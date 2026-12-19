const CACHE = "geb-lavori-v4";
// Pagina di partenza dell'app (dentro lo scope di registrazione): "/" su lavori.gebnautica.it, "/app-dipendente" altrove
const START = new URL(self.registration.scope).pathname.replace(/\/$/, "") || "/";

self.addEventListener("install", (e) => {
  self.skipWaiting();
  e.waitUntil(caches.open(CACHE).then((c) => c.add(START)).catch(() => {}));
});
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim()));
});
// Rete prima (sempre aggiornata), copia in cache per aprire l'app anche senza connessione. Le API non passano mai dalla cache.
self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.pathname.startsWith("/api/") || url.origin !== self.location.origin) return;
  e.respondWith(
    fetch(e.request).then((res) => {
      if (res.ok && res.type === "basic") {
        const copy = res.clone();
        caches.open(CACHE).then((c) => c.put(e.request, copy));
      }
      return res;
    }).catch(() => caches.match(e.request).then((r) => r || (e.request.mode === "navigate" ? caches.match(START) : Response.error())))
  );
});

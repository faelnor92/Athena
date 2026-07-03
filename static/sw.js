// Service worker minimal pour rendre Athena installable (PWA).
// Stratégie réseau d'abord (pas de cache agressif : évite une UI/API périmée).
const CACHE = "athena-shell-v1";
const SHELL = ["/", "/index.html", "/app.js", "/style.css", "/manifest.json"];

self.addEventListener("install", (e) => {
    self.skipWaiting();
    e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL).catch(() => {})));
});

self.addEventListener("activate", (e) => {
    e.waitUntil(
        caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
    );
    self.clients.claim();
});

self.addEventListener("fetch", (e) => {
    const req = e.request;
    // Ne jamais mettre en cache l'API : toujours réseau.
    if (req.method !== "GET" || new URL(req.url).pathname.startsWith("/api/")) {
        return;
    }
    // Réseau d'abord, repli cache hors-ligne pour le shell.
    e.respondWith(
        fetch(req).then((res) => {
            if (res && res.ok && SHELL.includes(new URL(req.url).pathname)) {
                const copy = res.clone();
                caches.open(CACHE).then((c) => c.put(req, copy));
            }
            return res;
        }).catch(() => caches.match(req))
    );
});


// Notifications PUSH (Web Push) : approbations HITL et fins de tâches longues.
self.addEventListener("push", (e) => {
    let data = {};
    try { data = e.data ? e.data.json() : {}; } catch (err) { data = { body: e.data && e.data.text() }; }
    e.waitUntil(self.registration.showNotification(data.title || "Athena", {
        body: data.body || "",
        icon: "/manifest-icon-192.png",
        badge: "/manifest-icon-192.png",
        data: { url: data.url || "/" },
    }));
});

self.addEventListener("notificationclick", (e) => {
    e.notification.close();
    const url = (e.notification.data && e.notification.data.url) || "/";
    e.waitUntil(clients.matchAll({ type: "window", includeUncontrolled: true }).then((list) => {
        for (const c of list) {
            if ("focus" in c) { c.navigate(url); return c.focus(); }
        }
        return clients.openWindow(url);
    }));
});

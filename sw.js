"use strict";
const CACHE_NAME = "dam-masjid-offline-v35";
const PRECACHE_URLS = [
  "./",
  "./index.html",
  "./manifest.json",
  "./assets/bg/bluemosque.jpg",
  "./assets/bg/kabah.jpg",
  "./assets/bg/kubah.jpg",
  "./assets/bg/malam.jpg",
  "./assets/bg/nabawi.jpg",
  "./assets/bg/sheikhzayed.jpg",
  "./assets/bg/thumbs/bluemosque.jpg",
  "./assets/bg/thumbs/kabah.jpg",
  "./assets/bg/thumbs/kubah.jpg",
  "./assets/bg/thumbs/malam.jpg",
  "./assets/bg/thumbs/nabawi.jpg",
  "./assets/bg/thumbs/sheikhzayed.jpg",
  "./assets/fonts/amiri-arabic-normal-400.woff2",
  "./assets/fonts/amiri-arabic-normal-700.woff2",
  "./assets/fonts/amiri-latin-normal-400.woff2",
  "./assets/fonts/amiri-latin-normal-700.woff2",
  "./assets/fonts/fonts.css",
  "./assets/fonts/inter-latin-normal-400.woff2",
  "./assets/fonts/inter-latin-normal-500.woff2",
  "./assets/fonts/inter-latin-normal-600.woff2",
  "./assets/fonts/inter-latin-normal-700.woff2",
  "./assets/fonts/inter-latin-normal-800.woff2",
  "./assets/fonts/lexend-latin-normal-400.woff2",
  "./assets/fonts/lexend-latin-normal-600.woff2",
  "./assets/fonts/lexend-latin-normal-700.woff2",
  "./assets/fonts/lexend-latin-normal-800.woff2",
  "./assets/fonts/merriweather-latin-italic-400.woff2",
  "./assets/fonts/merriweather-latin-normal-400.woff2",
  "./assets/fonts/merriweather-latin-normal-700.woff2",
  "./assets/fonts/merriweather-latin-normal-900.woff2",
  "./assets/fonts/montserrat-latin-normal-400.woff2",
  "./assets/fonts/montserrat-latin-normal-500.woff2",
  "./assets/fonts/montserrat-latin-normal-600.woff2",
  "./assets/fonts/montserrat-latin-normal-700.woff2",
  "./assets/fonts/montserrat-latin-normal-800.woff2",
  "./assets/fonts/nunito-latin-normal-400.woff2",
  "./assets/fonts/nunito-latin-normal-600.woff2",
  "./assets/fonts/nunito-latin-normal-700.woff2",
  "./assets/fonts/nunito-latin-normal-800.woff2",
  "./assets/fonts/nunito-latin-normal-900.woff2",
  "./assets/fonts/oswald-latin-normal-400.woff2",
  "./assets/fonts/oswald-latin-normal-500.woff2",
  "./assets/fonts/oswald-latin-normal-600.woff2",
  "./assets/fonts/oswald-latin-normal-700.woff2",
  "./assets/fonts/plus-jakarta-sans-latin-normal-400.woff2",
  "./assets/fonts/plus-jakarta-sans-latin-normal-500.woff2",
  "./assets/fonts/plus-jakarta-sans-latin-normal-600.woff2",
  "./assets/fonts/plus-jakarta-sans-latin-normal-700.woff2",
  "./assets/fonts/plus-jakarta-sans-latin-normal-800.woff2",
  "./assets/fonts/poppins-latin-normal-400.woff2",
  "./assets/fonts/poppins-latin-normal-500.woff2",
  "./assets/fonts/poppins-latin-normal-600.woff2",
  "./assets/fonts/poppins-latin-normal-700.woff2",
  "./assets/fonts/poppins-latin-normal-800.woff2",
  "./assets/fonts/rubik-arabic-normal-400.woff2",
  "./assets/fonts/rubik-arabic-normal-500.woff2",
  "./assets/fonts/rubik-arabic-normal-600.woff2",
  "./assets/fonts/rubik-arabic-normal-700.woff2",
  "./assets/fonts/rubik-latin-normal-400.woff2",
  "./assets/fonts/rubik-latin-normal-500.woff2",
  "./assets/fonts/rubik-latin-normal-600.woff2",
  "./assets/fonts/rubik-latin-normal-700.woff2",
  "./assets/icon.svg",
  "./assets/photos/kajian.jpg"
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(PRECACHE_URLS)).then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  if (url.pathname.startsWith("/api/")) return;
  if (req.mode === "navigate") {
    event.respondWith(
      caches.match("./index.html").then((cached) => {
        const net = fetch(req).then((res) => {
          if (res && res.ok) {
            const copy = res.clone();
            caches.open(CACHE_NAME).then((c) => c.put("./index.html", copy));
          }
          return res;
        }).catch(() => cached);
        return cached || net;
      })
    );
    return;
  }
  event.respondWith(
    caches.match(req).then((cached) => {
      if (cached) return cached;
      return fetch(req).then((res) => {
        if (res && res.ok) {
          const copy = res.clone();
          caches.open(CACHE_NAME).then((c) => c.put(req, copy));
        }
        return res;
      }).catch(() => cached);
    })
  );
});
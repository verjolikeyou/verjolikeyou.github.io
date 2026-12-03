// Service Worker 100% Hors-Ligne — Programme en 11ème (VerjoOnlyElevenProgram)
// Compatible GitHub Pages (sous-dossier ou racine) et PWABuilder Android APK
// Inclut : Cache Hors-Ligne (PDF + PDF.js + Assets) + Migration Offline + Notifications Horaires + Fin de Révision (Madagascar UTC+3)

const CACHE_NAME = 'prog-11eme-offline-v9';
const NOTIF_DB_NAME = 'verjo-eleven-notif-db';
const NOTIF_STORE_NAME = 'state';
const REVISION_COUNTDOWN_KEY = 'revisionCountdownV2';
const ONE_HOUR_MS = 60 * 60 * 1000;
const HOURLY_SCHEDULE_COUNT = 48; // Programme les 48 prochaines heures (1 notification / heure)

// Fichiers essentiels mis en cache dès l'installation (chemins relatifs ./)
const CORE_ASSETS = [
  './',
  './index.html',
  './manifest.json',
  './icon.svg',
  './pwa-192x192.png',
  './pwa-512x512.png',
  './pwa-maskable-512x512.png',
  './apple-touch-icon.png'
];

// Tous les 12 PDF du programme (racine ./ ainsi que ./pdfs/, ./pdf/ et ./assets/aistudio/)
const PDF_FILENAMES = [
  "carot.pdf",
  "Carot.pdf",
  "school%20bag.pdf",
  "school_bag.pdf",
  "School%20bag.pdf",
  "School_bag.pdf",
  "Etape%20d%27une%20fille.pdf",
  "Etape_d_une_fille.pdf",
  "etape%20d%27une%20fille.pdf",
  "etape_d_une_fille.pdf",
  "Fille.pdf",
  "fille.pdf",
  "crayon.pdf",
  "Crayon.pdf",
  "crayon1.pdf",
  "Crayon1.pdf",
  "princesse.pdf",
  "Princesse.pdf",
  "princesse1.pdf",
  "Princesse1.pdf",
  "fraise.pdf",
  "Fraise.pdf",
  "fraise1.pdf",
  "Fraise1.pdf",
  "panda.pdf",
  "Panda.pdf",
  "panda1.pdf",
  "Panda1.pdf",
  "fraise_8a13cc81.pdf",
  "fraise1_ce37244b.pdf",
  "panda_fb09720f.pdf",
  "panda1_78633843.pdf"
];

const PDF_ASSETS = [];
for (const name of PDF_FILENAMES) {
  PDF_ASSETS.push('./' + name);
  PDF_ASSETS.push('./pdfs/' + name);
  PDF_ASSETS.push('./pdf/' + name);
  PDF_ASSETS.push('./assets/aistudio/' + name);
}

// Librairie PDF.js locale + CDN pour rendu canvas 100% hors-ligne dans l'APK
const PDFJS_ASSETS = [
  "./pdf.min.js",
  "./pdf.worker.min.js",
  "./pdfs/pdf.min.js",
  "./pdfs/pdf.worker.min.js",
  "./pdf/pdf.min.js",
  "./pdf/pdf.worker.min.js",
  "https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.min.js",
  "https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.worker.min.js",
  "https://cdn.jsdelivr.net/npm/pdfjs-dist@3.11.174/build/pdf.min.js",
  "https://cdn.jsdelivr.net/npm/pdfjs-dist@3.11.174/build/pdf.worker.min.js"
];

const TRUSTED_CDN_ORIGINS = new Set([
  'https://cdnjs.cloudflare.com',
  'https://cdn.jsdelivr.net'
]);

function normalizeAssetBasename(rawPath) {
  const clean = (rawPath || '').split('?')[0].split('#')[0];
  const base = clean.substring(clean.lastIndexOf('/') + 1);
  let decoded = base;
  try {
    decoded = decodeURIComponent(base);
  } catch {
    try {
      decoded = decodeURI(base);
    } catch {
      decoded = base;
    }
  }
  return decoded
    .toLowerCase()
    .replace(/['\u2019\u2018_\s]+/g, ' ')
    .trim();
}

async function isValidPdfResponse(res) {
  if (!res || !res.ok) return false;
  try {
    const buf = await res.clone().arrayBuffer();
    if (!buf || buf.byteLength < 5) return false;
    const b = new Uint8Array(buf, 0, Math.min(buf.byteLength, 32));
    for (let i = 0; i <= b.length - 5; i++) {
      if (b[i] === 0x25 && b[i + 1] === 0x50 && b[i + 2] === 0x44 && b[i + 3] === 0x46 && b[i + 4] === 0x2D) {
        return true;
      }
    }
    return false;
  } catch {
    return false;
  }
}

async function isValidScriptResponse(res) {
  if (!res || !res.ok) return false;
  try {
    const text = await res.clone().text();
    if (!text || text.trim().length < 20) return false;
    const head = text.trim().slice(0, 64).toLowerCase();
    if (head.startsWith('<!doctype') || head.startsWith('<html')) {
      return false;
    }
    return true;
  } catch {
    return false;
  }
}

async function cacheAssetSafely(cache, url) {
  try {
    let res;
    try {
      res = await fetch(new Request(url, { cache: 'no-cache' }));
    } catch {
      res = await fetch(url);
    }
    if (!res || !res.ok) return false;
    const low = url.split('?')[0].toLowerCase();
    if (low.endsWith('.pdf')) {
      if (await isValidPdfResponse(res)) {
        await cache.put(url, res);
        return true;
      }
      return false;
    }
    if (low.endsWith('.js') || low.endsWith('.mjs')) {
      if (await isValidScriptResponse(res)) {
        await cache.put(url, res);
        return true;
      }
      return false;
    }
    await cache.put(url, res);
    return true;
  } catch {
    return false;
  }
}

async function findMatchingAssetInCache(cache, pathname, kind) {
  const targetNorm = normalizeAssetBasename(pathname);
  if (!targetNorm) return null;
  const keys = await cache.keys();
  for (const req of keys) {
    try {
      const reqUrl = new URL(req.url);
      const reqNorm = normalizeAssetBasename(reqUrl.pathname);
      if (reqNorm !== targetNorm) continue;
      const hit = await cache.match(req);
      if (!hit) continue;
      if (kind === 'pdf' && (await isValidPdfResponse(hit))) {
        return hit;
      }
      if (kind === 'js' && (await isValidScriptResponse(hit))) {
        return hit;
      }
    } catch {
      // Ignore malformed cached key
    }
  }
  return null;
}

async function migrateOldOfflineCaches(targetCache) {
  try {
    const names = await caches.keys();
    for (const name of names) {
      if (name === CACHE_NAME || !name.startsWith('prog-11eme-')) continue;
      const oldCache = await caches.open(name);
      const keys = await oldCache.keys();
      for (const req of keys) {
        try {
          const low = req.url.split('?')[0].toLowerCase();
          if (!low.endsWith('.pdf') && !low.includes('pdf.min.js') && !low.includes('pdf.worker.min.js')) {
            continue;
          }
          const already = await targetCache.match(req);
          if (already) continue;
          const oldRes = await oldCache.match(req);
          if (!oldRes) continue;
          if (low.endsWith('.pdf')) {
            if (await isValidPdfResponse(oldRes)) {
              await targetCache.put(req, oldRes);
            }
          } else if (await isValidScriptResponse(oldRes)) {
            await targetCache.put(req, oldRes);
          }
        } catch {
          // Ignore individual migration errors
        }
      }
    }
  } catch {
    // Ignore cache migration failures
  }
}

// Messages différents qui tournent à chaque notification pour rappeler de regarder VerjoOnlyElevenProgram
const DAILY_REMINDERS = [
  {
    title: 'VerjoOnlyElevenProgram — Rappel du jour 📚',
    body: "N'oublie pas de regarder VerjoOnlyElevenProgram aujourd'hui pour réviser tes leçons !"
  },
  {
    title: 'VerjoOnlyElevenProgram — Exercices ✏️',
    body: "C'est le moment de pratiquer tes exercices sur VerjoOnlyElevenProgram !"
  },
  {
    title: 'VerjoOnlyElevenProgram — Lecture & Dictée 📖',
    body: "As-tu relu ta lecture ou ta dictée préparée sur VerjoOnlyElevenProgram aujourd'hui ?"
  },
  {
    title: 'VerjoOnlyElevenProgram — Mathématiques 🧮',
    body: "Quelques calculs et du système métrique t'attendent dans VerjoOnlyElevenProgram !"
  },
  {
    title: 'VerjoOnlyElevenProgram — Leçons de chose 🐾',
    body: "Découvre ou relis les leçons de chose et les animaux sur VerjoOnlyElevenProgram !"
  },
  {
    title: 'VerjoOnlyElevenProgram — Français 🔤',
    body: "Révise l'orthographe, la grammaire et la conjugaison dans VerjoOnlyElevenProgram !"
  },
  {
    title: 'VerjoOnlyElevenProgram — Atelier Dessin 🎨',
    body: "Envie de dessiner et d'apprendre en t'amusant ? Ouvre VerjoOnlyElevenProgram !"
  },
  {
    title: 'VerjoOnlyElevenProgram — Hors-ligne 📲',
    body: "Même sans internet, VerjoOnlyElevenProgram est prêt pour ta petite révision du jour !"
  },
  {
    title: 'VerjoOnlyElevenProgram — Champion du jour 🏆',
    body: "5 minutes sur VerjoOnlyElevenProgram suffisent pour garder ton avance en 11ème !"
  },
  {
    title: 'VerjoOnlyElevenProgram — Méthode Boscher ✨',
    body: "Passe faire un tour sur VerjoOnlyElevenProgram et choisis ta leçon du jour !"
  },
  {
    title: 'VerjoOnlyElevenProgram — Conjugaison ✍️',
    body: "Révise le verbe avoir au présent et les pronoms personnels sur VerjoOnlyElevenProgram !"
  },
  {
    title: 'VerjoOnlyElevenProgram — Soustractions 📐',
    body: "Entraîne-toi sur les soustractions avec et sans retenue dans VerjoOnlyElevenProgram !"
  },
  {
    title: 'VerjoOnlyElevenProgram — Articles définis 📝',
    body: "N'oublie pas le, la, l' et les sur VerjoOnlyElevenProgram !"
  },
  {
    title: 'VerjoOnlyElevenProgram — Révision Express ⭐',
    body: "Un petit coup d'oeil sur VerjoOnlyElevenProgram aujourd'hui pour tout retenir !"
  }
];

// Helpers IndexedDB (fonctionne 100% hors-ligne même quand l'application est fermée)
function openNotifDB() {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(NOTIF_DB_NAME, 1);
    req.onupgradeneeded = () => {
      const db = req.result;
      if (!db.objectStoreNames.contains(NOTIF_STORE_NAME)) {
        db.createObjectStore(NOTIF_STORE_NAME);
      }
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

async function getNotifState(key, defaultValue = null) {
  try {
    const db = await openNotifDB();
    return await new Promise((resolve) => {
      const tx = db.transaction(NOTIF_STORE_NAME, 'readonly');
      const req = tx.objectStore(NOTIF_STORE_NAME).get(key);
      req.onsuccess = () => resolve(req.result !== undefined ? req.result : defaultValue);
      req.onerror = () => resolve(defaultValue);
    });
  } catch {
    return defaultValue;
  }
}

async function setNotifState(key, value) {
  try {
    const db = await openNotifDB();
    await new Promise((resolve) => {
      const tx = db.transaction(NOTIF_STORE_NAME, 'readwrite');
      tx.objectStore(NOTIF_STORE_NAME).put(value, key);
      tx.oncomplete = () => resolve();
      tx.onerror = () => resolve();
    });
  } catch {
    // Ignore storage errors silently
  }
}

function getTodayKey(date = new Date()) {
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, '0');
  const d = String(date.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

function getHourKey(date = new Date()) {
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, '0');
  const d = String(date.getDate()).padStart(2, '0');
  const h = String(date.getHours()).padStart(2, '0');
  return `${y}-${m}-${d}-${h}`;
}

function getHourIndex(date = new Date()) {
  return Math.floor(date.getTime() / ONE_HOUR_MS);
}

async function checkNotificationPermission() {
  if (typeof Notification !== 'undefined' && Notification.permission) {
    return Notification.permission === 'granted';
  }
  return await getNotifState('notifPermissionGranted', false);
}

// Notification et synchronisation hors-ligne pour la fin du compte à rebours de révision (Vendredi 16h00 Madagascar)
async function scheduleRevisionEndTrigger(state) {
  if (!state || !Number.isFinite(state.endMs)) return;
  if (state.completed || state.endNotifSent || Date.now() >= state.endMs) return;
  if (!(await checkNotificationPermission())) return;
  if (typeof TimestampTrigger === 'undefined') return;

  try {
    const existing = await self.registration.getNotifications({ includeTriggered: true });
    const tag = 'verjo-revision-end-' + state.endMs;
    if (existing.some((n) => n.tag === tag)) return;
    await self.registration.showNotification('Session de révision terminée ! ⏰', {
      body: 'La session de révision est arrivée à son terme (vendredi à 16 h 00, heure de Madagascar).',
      icon: './pwa-192x192.png',
      badge: './pwa-192x192.png',
      tag,
      renotify: true,
      vibrate: [200, 100, 200],
      showTrigger: new TimestampTrigger(state.endMs),
      data: { url: './' }
    });
  } catch {
    // TimestampTrigger non supporté sur ce navigateur
  }
}

async function checkAndSendRevisionEndNotification() {
  const state = await getNotifState(REVISION_COUNTDOWN_KEY, null);
  if (!state || !Number.isFinite(state.endMs)) return;
  const now = Date.now();
  if (now < state.endMs) return;

  if (!state.completed) {
    state.completed = true;
    await setNotifState(REVISION_COUNTDOWN_KEY, state);
  }
  if (state.endNotifSent) return;
  if (!(await checkNotificationPermission())) return;

  state.endNotifSent = true;
  await setNotifState(REVISION_COUNTDOWN_KEY, state);

  return self.registration.showNotification('Session de révision terminée ! ✅', {
    body: 'La période de révision programmée jusqu’au vendredi à 16 h 00 (heure de Madagascar) est officiellement achevée.',
    icon: './pwa-192x192.png',
    badge: './pwa-192x192.png',
    tag: 'verjo-revision-end-' + state.endMs,
    renotify: true,
    vibrate: [200, 100, 200],
    data: { url: './' }
  });
}

// Notification instantanée lors de la première installation de l'application
async function sendInstantInstallNotification(forceIfNotSent = true) {
  if (!(await checkNotificationPermission())) return;
  const alreadySent = await getNotifState('installedNotifSent', false);
  if (alreadySent && forceIfNotSent) return;

  const now = Date.now();
  await setNotifState('installedNotifSent', true);
  await setNotifState('appInstalled', true);
  await setNotifState('lastHourlyNotifAt', now);
  await setNotifState('lastHourKey', getHourKey());

  return self.registration.showNotification('VerjoOnlyElevenProgram installé ! 🎉', {
    body: "Bravo ! L'application VerjoOnlyElevenProgram est installée. Tu recevras un rappel différent chaque heure, même hors-ligne !",
    icon: './pwa-192x192.png',
    badge: './pwa-192x192.png',
    tag: 'verjo-first-install',
    renotify: true,
    vibrate: [200, 100, 200],
    data: { url: './' }
  });
}

// Envoi d'une notification différente chaque heure (même fermé et offline, si installé & accepté)
async function checkAndSendHourlyReminder() {
  await checkAndSendRevisionEndNotification();

  if (!(await checkNotificationPermission())) return;

  const isInstalled = await getNotifState('appInstalled', false);
  if (!isInstalled) return;

  const now = Date.now();
  const currentHourKey = getHourKey();
  const lastHourKey = await getNotifState('lastHourKey', '');
  const lastHourlyAt = await getNotifState('lastHourlyNotifAt', 0);

  if (lastHourKey === currentHourKey) return;
  if (lastHourlyAt && now - lastHourlyAt < ONE_HOUR_MS) return;

  const savedHourlyIndex = await getNotifState('hourlyIndex', null);
  const savedDailyIndex = await getNotifState('dailyIndex', getHourIndex());
  const rawIndex = Number.isInteger(savedHourlyIndex)
    ? savedHourlyIndex
    : Number.isInteger(savedDailyIndex)
      ? savedDailyIndex
      : getHourIndex();

  const index = ((rawIndex % DAILY_REMINDERS.length) + DAILY_REMINDERS.length) % DAILY_REMINDERS.length;
  const reminder = DAILY_REMINDERS[index];
  const nextIndex = (index + 1) % DAILY_REMINDERS.length;

  await setNotifState('lastHourlyNotifAt', now);
  await setNotifState('lastHourKey', currentHourKey);
  await setNotifState('lastDailyDate', getTodayKey());
  await setNotifState('hourlyIndex', nextIndex);
  await setNotifState('dailyIndex', nextIndex);

  return self.registration.showNotification(reminder.title, {
    body: reminder.body,
    icon: './pwa-192x192.png',
    badge: './pwa-192x192.png',
    tag: 'verjo-hourly-reminder-' + currentHourKey,
    renotify: true,
    vibrate: [150, 80, 150],
    data: { url: './' }
  });
}

async function checkAndSendDailyReminder() {
  return checkAndSendHourlyReminder();
}

// Programmation de déclencheurs locaux hors-ligne (TimestampTrigger si supporté) toutes les 1 heure (48h d'avance)
async function scheduleUpcomingOfflineTriggers() {
  const revState = await getNotifState(REVISION_COUNTDOWN_KEY, null);
  if (revState) {
    await scheduleRevisionEndTrigger(revState);
  }

  if (!(await checkNotificationPermission())) return;
  if (typeof TimestampTrigger === 'undefined') return;

  const isInstalled = await getNotifState('appInstalled', false);
  if (!isInstalled) return;

  try {
    const existing = await self.registration.getNotifications({ includeTriggered: true });
    const existingTags = new Set(existing.map((n) => n.tag));
    const lastHourlyAt = await getNotifState('lastHourlyNotifAt', 0);
    const baseHour = getHourIndex();

    for (let offset = 1; offset <= HOURLY_SCHEDULE_COUNT; offset++) {
      const target = new Date();
      target.setMinutes(0, 0, 0);
      target.setHours(target.getHours() + offset);

      if (lastHourlyAt && target.getTime() - lastHourlyAt < ONE_HOUR_MS / 2) {
        continue;
      }

      const hourKey = getHourKey(target);
      const tag = `verjo-scheduled-${hourKey}`;

      if (!existingTags.has(tag)) {
        const msg = DAILY_REMINDERS[(baseHour + offset) % DAILY_REMINDERS.length];
        await self.registration.showNotification(msg.title, {
          body: msg.body,
          icon: './pwa-192x192.png',
          badge: './pwa-192x192.png',
          tag,
          renotify: true,
          vibrate: [150, 80, 150],
          showTrigger: new TimestampTrigger(target.getTime()),
          data: { url: './' }
        });
      }
    }
  } catch {
    // TimestampTrigger non disponible sur ce navigateur
  }
}

// Installation : mise en cache immédiate de tous les fichiers + PDF + PDF.js
self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then(async (cache) => {
      await migrateOldOfflineCaches(cache);
      const allUrls = [...CORE_ASSETS, ...PDF_ASSETS, ...PDFJS_ASSETS];
      await Promise.allSettled(allUrls.map((url) => cacheAssetSafely(cache, url)));
    }).then(() => setNotifState('swInstalledAt', Date.now()))
  );
  self.skipWaiting();
});

// Activation : migration des PDF/JS déjà en cache, nettoyage des anciens caches et notifications
self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    const targetCache = await caches.open(CACHE_NAME);
    await migrateOldOfflineCaches(targetCache);
    const cacheNames = await caches.keys();
    await Promise.all(
      cacheNames
        .filter((name) => name !== CACHE_NAME)
        .map((name) => caches.delete(name))
    );
    await self.clients.claim();

    const alreadyInstalled = await getNotifState('appInstalled', false);
    const clients = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
    const hasClients = clients && clients.length > 0;
    if (alreadyInstalled || hasClients) {
      await sendInstantInstallNotification(true);
      await checkAndSendRevisionEndNotification();
      await scheduleUpcomingOfflineTriggers();
    }
  })());
});

// Réception de messages Push
self.addEventListener('push', (event) => {
  event.waitUntil((async () => {
    if (!(await checkNotificationPermission())) return;

    const reminder = DAILY_REMINDERS[getHourIndex() % DAILY_REMINDERS.length];
    let title = reminder.title;
    let body = reminder.body;
    let url = './';

    if (event.data) {
      try {
        const payload = event.data.json();
        if (payload.title) title = payload.title;
        if (payload.body) body = payload.body;
        if (payload.url) url = payload.url;
      } catch {
        const text = event.data.text();
        if (text) body = text;
      }
    }

    await setNotifState('lastHourlyNotifAt', Date.now());
    await setNotifState('lastHourKey', getHourKey());

    await self.registration.showNotification(title, {
      body,
      icon: './pwa-192x192.png',
      badge: './pwa-192x192.png',
      tag: 'verjo-push-' + getHourKey(),
      renotify: true,
      vibrate: [200, 100, 200],
      data: { url }
    });
  })());
});

// Synchronisation périodique en arrière-plan
self.addEventListener('periodicsync', (event) => {
  if (event.tag === 'verjo-hourly-reminder' || event.tag === 'verjo-daily-reminder') {
    event.waitUntil(
      checkAndSendHourlyReminder().then(() => scheduleUpcomingOfflineTriggers())
    );
  }
});

// Background Sync fallback
self.addEventListener('sync', (event) => {
  if (event.tag === 'verjo-hourly-check' || event.tag === 'verjo-daily-check') {
    event.waitUntil(
      checkAndSendHourlyReminder().then(() => scheduleUpcomingOfflineTriggers())
    );
  }
});

// Clic sur une notification
self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  const targetUrl = (event.notification.data && event.notification.data.url) || './';

  event.waitUntil(
    self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then((clientList) => {
      for (const client of clientList) {
        if ('focus' in client) {
          return client.focus();
        }
      }
      if (self.clients.openWindow) {
        return self.clients.openWindow(targetUrl);
      }
    })
  );
});

// Communication avec la page
self.addEventListener('message', (event) => {
  const data = event.data || {};
  if (data.type === 'APP_INSTALLED') {
    event.waitUntil((async () => {
      await setNotifState('appInstalled', true);
      if (data.granted) {
        await setNotifState('notifPermissionGranted', true);
      }
      await sendInstantInstallNotification(true);
      await scheduleUpcomingOfflineTriggers();
    })());
  } else if (data.type === 'NOTIF_PERMISSION_GRANTED') {
    event.waitUntil((async () => {
      await setNotifState('notifPermissionGranted', true);
      if (data.installed) {
        await setNotifState('appInstalled', true);
      }
      await sendInstantInstallNotification(true);
      await scheduleUpcomingOfflineTriggers();
    })());
  } else if (data.type === 'CHECK_HOURLY_NOTIF' || data.type === 'CHECK_DAILY_NOTIF') {
    event.waitUntil((async () => {
      if (data.granted) {
        await setNotifState('notifPermissionGranted', true);
      }
      if (data.installed) {
        await setNotifState('appInstalled', true);
      }
      await checkAndSendHourlyReminder();
      await scheduleUpcomingOfflineTriggers();
    })());
  } else if (data.type === 'SYNC_REVISION_COUNTDOWN') {
    event.waitUntil((async () => {
      if (Number.isFinite(data.startMs) && Number.isFinite(data.endMs)) {
        const current = (await getNotifState(REVISION_COUNTDOWN_KEY, null)) || {};
        const updated = {
          startMs: data.startMs,
          endMs: data.endMs,
          completed: Boolean(data.completed) || Date.now() >= data.endMs,
          endNotifSent: Boolean(current.endNotifSent)
        };
        await setNotifState(REVISION_COUNTDOWN_KEY, updated);
        await scheduleRevisionEndTrigger(updated);
      }
    })());
  } else if (data.type === 'PRECACHE_OFFLINE_ASSETS') {
    event.waitUntil((async () => {
      const cache = await caches.open(CACHE_NAME);
      const urls = Array.isArray(data.urls) && data.urls.length
        ? data.urls
        : [...PDF_ASSETS, ...PDFJS_ASSETS];
      await Promise.allSettled(urls.map((u) => cacheAssetSafely(cache, u)));
    })());
  }
});

// Interception des requêtes : Cache-First 100% hors-ligne (PDF + PDF.js + Assets locaux)
self.addEventListener('fetch', (event) => {
  if (event.request.method !== 'GET') return;

  const url = new URL(event.request.url);
  const isSameOrigin = url.origin === self.location.origin;
  const isTrustedCdn = TRUSTED_CDN_ORIGINS.has(url.origin);

  if (!isSameOrigin && !isTrustedCdn) {
    return;
  }

  if (isSameOrigin && event.request.mode === 'navigate') {
    event.waitUntil(
      checkAndSendHourlyReminder().then(() => scheduleUpcomingOfflineTriggers())
    );

    event.respondWith(
      caches.match(event.request, { ignoreSearch: true }).then((cached) => {
        if (cached) return cached;
        return caches.match('./index.html').then((fallback) => {
          if (fallback) return fallback;
          return fetch(event.request).then((networkResponse) => {
            if (networkResponse && networkResponse.ok) {
              const copy = networkResponse.clone();
              caches.open(CACHE_NAME).then((cache) => cache.put('./index.html', copy));
            }
            return networkResponse;
          }).catch(() => caches.match('./'));
        });
      })
    );
    return;
  }

  const lowPath = url.pathname.toLowerCase();
  const isPdfRequest = lowPath.endsWith('.pdf');
  const isScriptRequest = lowPath.endsWith('.js') || lowPath.endsWith('.mjs');

  event.respondWith((async () => {
    const cache = await caches.open(CACHE_NAME);
    const directCached = await cache.match(event.request, { ignoreSearch: true });
    if (directCached) {
      if (isPdfRequest) {
        if (await isValidPdfResponse(directCached)) return directCached;
      } else if (isScriptRequest) {
        if (await isValidScriptResponse(directCached)) return directCached;
      } else {
        return directCached;
      }
    }

    if (isPdfRequest) {
      const normalizedPdf = await findMatchingAssetInCache(cache, url.pathname, 'pdf');
      if (normalizedPdf) {
        return normalizedPdf;
      }
    } else if (isScriptRequest) {
      const base = normalizeAssetBasename(url.pathname);
      if (base === 'pdf.min.js' || base === 'pdf.worker.min.js' || base === 'pdf.mjs' || base === 'pdf.worker.mjs') {
        const normalizedJs = await findMatchingAssetInCache(cache, url.pathname, 'js');
        if (normalizedJs) {
          return normalizedJs;
        }
      }
    }

    try {
      const networkResponse = await fetch(event.request);
      if (networkResponse && networkResponse.status === 200) {
        if (isPdfRequest) {
          if (await isValidPdfResponse(networkResponse)) {
            await cache.put(event.request, networkResponse.clone());
          }
        } else if (isScriptRequest) {
          if (await isValidScriptResponse(networkResponse)) {
            await cache.put(event.request, networkResponse.clone());
          }
        } else {
          await cache.put(event.request, networkResponse.clone());
        }
      }
      return networkResponse;
    } catch {
      if (isPdfRequest || isScriptRequest || isTrustedCdn) {
        return new Response('', { status: 503, statusText: 'Offline Resource Unavailable' });
      }
      const fallbackHtml = await cache.match('./index.html');
      return fallbackHtml || new Response('', { status: 503, statusText: 'Offline' });
    }
  })());
});

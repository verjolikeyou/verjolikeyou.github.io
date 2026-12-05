// Service Worker 100% Hors-Ligne — Programme en 11ème (VerjoOnlyElevenProgram)
// Compatible GitHub Pages, Serveur Python local, Vite PWA et PWABuilder Android APK
// Inclut : Cache Hors-Ligne (12 PDF Dessin + PDF.js + Audio PA ./pa-alert.wav) + Migration Offline
// + Alertes PA toutes les 30 minutes dès 19h00 Madagascar (2026-12-05) pour l'examen du Lundi 07 décembre 2026

const CACHE_NAME = 'prog-11eme-offline-v10';
const NOTIF_DB_NAME = 'verjo-eleven-notif-db';
const NOTIF_STORE_NAME = 'state';
const REVISION_COUNTDOWN_KEY = 'revisionCountdownV2';

const THIRTY_MIN_MS = 30 * 60 * 1000;
const ONE_HOUR_MS = 60 * 60 * 1000;
// 19h00m00s heure de Madagascar (UTC+3) le 05 décembre 2026 = 16h00m00s UTC
const PA_ANCHOR_UTC_MS = Date.UTC(2026, 11, 5, 16, 0, 0, 0);
const PA_SCHEDULE_COUNT = 96; // 48 heures d'avance = 1 alerte toutes les 30 minutes
const MADA_OFFSET_MS = 3 * 60 * 60 * 1000;

// Fichiers essentiels mis en cache dès l'installation (chemins relatifs ./)
const CORE_ASSETS = [
  './',
  './index.html',
  './manifest.json',
  './icon.svg',
  './pwa-192x192.png',
  './pwa-512x512.png',
  './pwa-maskable-512x512.png',
  './apple-touch-icon.png',
  './pa-alert.wav'
];

// Uniquement les 12 PDF existants du programme Dessin (les PDF de référence Cours/Géométrie ne sont jamais chargés)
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
          if (!low.endsWith('.pdf') && !low.includes('pdf.min.js') && !low.includes('pdf.worker.min.js') && !low.endsWith('.wav')) {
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
          } else if (low.endsWith('.wav')) {
            await targetCache.put(req, oldRes);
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

// Nouvelles alertes système PA (Public Address) toutes les 30 min — VerjoOnlyElevenProgram / Examen Lundi 07 décembre 2026
const PA_SYSTEM_ALERTS = [
  {
    title: 'ALERTE PA · VerjoOnlyElevenProgram — Examen 07 Décembre 2026',
    body: "Protocole de révision activé. L'examen officiel commence Lundi 07 décembre 2026. Ouvre VerjoOnlyElevenProgram maintenant.",
    speech: "Attention. Alerte système Verjo Only Eleven Program. Protocole d'examen activé. Rappel prioritaire : l'examen commence lundi sept décembre deux mille vingt-six. Préparez vos révisions immédiatement."
  },
  {
    title: 'SYSTÈME PA · VerjoOnlyElevenProgram — Conjugaison & Verbe Avoir',
    body: "Cycle 30 minutes : révise « On conjugue le verbe avoir au temps présent » avant l'examen du Lundi 07 décembre 2026.",
    speech: "Transmission haute priorité, Verjo Only Eleven Program. Vérification de conjugaison requise. Révisez le verbe avoir au temps présent et les pronoms personnels sujets. L'examen débute lundi sept décembre deux mille vingt-six."
  },
  {
    title: 'COMMANDEMENT PA · VerjoOnlyElevenProgram — Géométrie',
    body: "Contrôle des lignes horizontales, verticales, brisées, courbes, perpendiculaires et parallèles pour Lundi 07 décembre 2026.",
    speech: "Alerte du module géométrie, Verjo Only Eleven Program. Contrôlez les lignes perpendiculaires et les lignes parallèles. Échéance confirmée : lundi sept décembre deux mille vingt-six."
  },
  {
    title: 'BASE PA · VerjoOnlyElevenProgram — Calcul & Arithmétique',
    body: "Séquence soustractions et décomposition prête hors-ligne. Épreuves le Lundi 07 décembre 2026.",
    speech: "Système d'alerte Verjo Only Eleven Program. Initialisation du module arithmétique. Entraînez-vous aux soustractions et au système métrique avant l'examen de lundi sept décembre deux mille vingt-six."
  },
  {
    title: 'DÉFENSE EXAMEN · VerjoOnlyElevenProgram — Rappel 30 min',
    body: "Compte à rebours verrouillé sur Lundi 07 décembre 2026. Chaque session de 30 minutes renforce ta maîtrise.",
    speech: "Ici le système central Verjo Only Eleven Program. Chaque cycle de trente minutes est décisif. Maintenez votre concentration pour l'examen du lundi sept décembre deux mille vingt-six."
  },
  {
    title: 'SCAN SYSTÈME · VerjoOnlyElevenProgram — Français & Dictée',
    body: "Vérifie l'orthographe, les articles définis et la dictée préparée avant Lundi 07 décembre 2026.",
    speech: "Balayage de révision en cours sur Verjo Only Eleven Program. Module français : vérifiez les sons et la grammaire. L'examen officiel démarre lundi sept décembre deux mille vingt-six."
  },
  {
    title: 'STATION PA · VerjoOnlyElevenProgram — Leçons de Chose & Anglais',
    body: "Passe en revue les animaux et les salutations en anglais. Examen Lundi 07 décembre 2026.",
    speech: "Annonce générale Verjo Only Eleven Program. Modules anglais et leçons de chose en attente de validation. Préparez-vous pour lundi sept décembre deux mille vingt-six."
  },
  {
    title: 'PROTOCOLE OFFLINE · VerjoOnlyElevenProgram — Alerte Continue',
    body: "L'application reste prête sans connexion. Révise 10 minutes pour réussir dès Lundi 07 décembre 2026 !",
    speech: "Protocole hors-ligne opérationnel, Verjo Only Eleven Program. Tous les cours sont actifs sans connexion. Objectif examen : lundi sept décembre deux mille vingt-six."
  }
];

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

function getSlotIndex(utcMs = Date.now()) {
  if (utcMs < PA_ANCHOR_UTC_MS) return -1;
  return Math.floor((utcMs - PA_ANCHOR_UTC_MS) / THIRTY_MIN_MS);
}

function formatMadaSlotClock(utcMs) {
  const d = new Date(utcMs + MADA_OFFSET_MS);
  const hh = String(d.getUTCHours()).padStart(2, '0');
  const mm = String(d.getUTCMinutes()).padStart(2, '0');
  return `${hh}h${mm}`;
}

async function checkNotificationPermission() {
  if (typeof Notification !== 'undefined' && Notification.permission) {
    return Notification.permission === 'granted';
  }
  return await getNotifState('notifPermissionGranted', false);
}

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
      sound: './pa-alert.wav',
      tag,
      renotify: true,
      vibrate: [220, 90, 220, 90, 420],
      showTrigger: new TimestampTrigger(state.endMs),
      data: { url: './?pa_alert=1' }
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
    sound: './pa-alert.wav',
    tag: 'verjo-revision-end-' + state.endMs,
    renotify: true,
    vibrate: [220, 90, 220, 90, 420],
    data: { url: './?pa_alert=1' }
  });
}

async function sendInstantInstallNotification(forceIfNotSent = true) {
  if (!(await checkNotificationPermission())) return;
  const alreadySent = await getNotifState('installedNotifSentV10', false);
  if (alreadySent && forceIfNotSent) return;

  await setNotifState('installedNotifSentV10', true);
  await setNotifState('appInstalled', true);

  return self.registration.showNotification('SYSTÈME PA ACTIF · VerjoOnlyElevenProgram 🚨', {
    body: "Alertes vocales PA programmées dès 19h00 (Madagascar) puis toutes les 30 minutes jusqu'à l'examen du Lundi 07 décembre 2026 !",
    icon: './pwa-192x192.png',
    badge: './pwa-192x192.png',
    sound: './pa-alert.wav',
    tag: 'verjo-pa-system-armed',
    renotify: true,
    requireInteraction: true,
    vibrate: [220, 90, 220, 90, 420],
    data: { url: './?pa_alert=1', slotIndex: 0, speech: PA_SYSTEM_ALERTS[0].speech }
  });
}

// Envoi d'une alerte PA toutes les 30 minutes à partir de 19h00 Madagascar (2026-12-05)
async function checkAndSendHalfHourPaAlert() {
  await checkAndSendRevisionEndNotification();
  if (!(await checkNotificationPermission())) return;

  const now = Date.now();
  if (now < PA_ANCHOR_UTC_MS) return;

  const currentSlot = getSlotIndex(now);
  const lastSlot = await getNotifState('lastPaSlotSent', -1);
  if (currentSlot <= lastSlot) return;

  const alertObj = PA_SYSTEM_ALERTS[((currentSlot % PA_SYSTEM_ALERTS.length) + PA_SYSTEM_ALERTS.length) % PA_SYSTEM_ALERTS.length];
  const slotClock = formatMadaSlotClock(PA_ANCHOR_UTC_MS + currentSlot * THIRTY_MIN_MS);

  await setNotifState('lastPaSlotSent', currentSlot);
  await setNotifState('lastHourlyNotifAt', now);

  const clients = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
  for (const client of clients) {
    try {
      client.postMessage({
        type: 'PLAY_PA_BROADCAST',
        slotIndex: currentSlot,
        slotClock,
        speech: alertObj.speech
      });
    } catch {
      // Ignore postMessage failure
    }
  }

  return self.registration.showNotification(`${alertObj.title} [${slotClock}]`, {
    body: alertObj.body,
    icon: './pwa-192x192.png',
    badge: './pwa-192x192.png',
    sound: './pa-alert.wav',
    tag: `verjo-pa-30m-${currentSlot}`,
    renotify: true,
    requireInteraction: true,
    vibrate: [220, 90, 220, 90, 450],
    data: {
      url: `./?pa_alert=1&slot=${currentSlot}`,
      slotIndex: currentSlot,
      speech: alertObj.speech
    }
  });
}

async function checkAndSendHourlyReminder() {
  return checkAndSendHalfHourPaAlert();
}

// Programmation de 96 déclencheurs locaux hors-ligne toutes les 30 minutes (48h d'avance) à partir de 19h00 Madagascar
async function scheduleUpcomingOfflineTriggers() {
  const revState = await getNotifState(REVISION_COUNTDOWN_KEY, null);
  if (revState) {
    await scheduleRevisionEndTrigger(revState);
  }

  if (!(await checkNotificationPermission())) return;
  if (typeof TimestampTrigger === 'undefined') return;

  try {
    const existing = await self.registration.getNotifications({ includeTriggered: true });
    const existingTags = new Set(existing.map((n) => n.tag));
    const now = Date.now();
    const firstFutureSlot = now <= PA_ANCHOR_UTC_MS
      ? 0
      : Math.floor((now - PA_ANCHOR_UTC_MS) / THIRTY_MIN_MS) + 1;

    for (let i = 0; i < PA_SCHEDULE_COUNT; i++) {
      const slotIndex = firstFutureSlot + i;
      const fireAtMs = PA_ANCHOR_UTC_MS + slotIndex * THIRTY_MIN_MS;
      if (fireAtMs <= now + 5000) continue;

      const tag = `verjo-pa-30m-${slotIndex}`;
      if (existingTags.has(tag)) continue;

      const alertObj = PA_SYSTEM_ALERTS[slotIndex % PA_SYSTEM_ALERTS.length];
      const slotClock = formatMadaSlotClock(fireAtMs);

      await self.registration.showNotification(`${alertObj.title} [${slotClock}]`, {
        body: alertObj.body,
        icon: './pwa-192x192.png',
        badge: './pwa-192x192.png',
        sound: './pa-alert.wav',
        tag,
        renotify: true,
        requireInteraction: true,
        vibrate: [220, 90, 220, 90, 450],
        showTrigger: new TimestampTrigger(fireAtMs),
        data: {
          url: `./?pa_alert=1&slot=${slotIndex}`,
          slotIndex,
          speech: alertObj.speech
        }
      });
    }
  } catch {
    // TimestampTrigger non disponible sur ce navigateur
  }
}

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
    const permGranted = await checkNotificationPermission();
    const clients = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
    if (alreadyInstalled || permGranted || (clients && clients.length > 0)) {
      await checkAndSendRevisionEndNotification();
      await checkAndSendHalfHourPaAlert();
      await scheduleUpcomingOfflineTriggers();
    }
  })());
});

self.addEventListener('push', (event) => {
  event.waitUntil((async () => {
    if (!(await checkNotificationPermission())) return;
    const slot = Math.max(0, getSlotIndex(Date.now()));
    const alertObj = PA_SYSTEM_ALERTS[slot % PA_SYSTEM_ALERTS.length];
    let title = alertObj.title;
    let body = alertObj.body;
    let url = `./?pa_alert=1&slot=${slot}`;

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

    await setNotifState('lastPaSlotSent', slot);
    await self.registration.showNotification(title, {
      body,
      icon: './pwa-192x192.png',
      badge: './pwa-192x192.png',
      sound: './pa-alert.wav',
      tag: 'verjo-pa-push-' + slot,
      renotify: true,
      requireInteraction: true,
      vibrate: [220, 90, 220, 90, 450],
      data: { url, slotIndex: slot, speech: alertObj.speech }
    });
  })());
});

self.addEventListener('periodicsync', (event) => {
  if (
    event.tag === 'verjo-pa-30m-reminder' ||
    event.tag === 'verjo-hourly-reminder' ||
    event.tag === 'verjo-daily-reminder'
  ) {
    event.waitUntil(
      checkAndSendHalfHourPaAlert().then(() => scheduleUpcomingOfflineTriggers())
    );
  }
});

self.addEventListener('sync', (event) => {
  if (
    event.tag === 'verjo-pa-30m-check' ||
    event.tag === 'verjo-hourly-check' ||
    event.tag === 'verjo-daily-check'
  ) {
    event.waitUntil(
      checkAndSendHalfHourPaAlert().then(() => scheduleUpcomingOfflineTriggers())
    );
  }
});

self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  const notifData = event.notification.data || {};
  const targetUrl = notifData.url || './?pa_alert=1';

  event.waitUntil(
    self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then(async (clientList) => {
      for (const client of clientList) {
        if ('focus' in client) {
          await client.focus();
          client.postMessage({
            type: 'PLAY_PA_BROADCAST',
            slotIndex: notifData.slotIndex || 0,
            speech: notifData.speech || PA_SYSTEM_ALERTS[0].speech
          });
          return;
        }
      }
      if (self.clients.openWindow) {
        return self.clients.openWindow(targetUrl);
      }
    })
  );
});

self.addEventListener('message', (event) => {
  const data = event.data || {};
  if (data.type === 'APP_INSTALLED' || data.type === 'NOTIF_PERMISSION_GRANTED' || data.type === 'ACTIVATE_PA_ALERTS') {
    event.waitUntil((async () => {
      await setNotifState('notifPermissionGranted', true);
      if (data.installed || data.type === 'APP_INSTALLED') {
        await setNotifState('appInstalled', true);
      }
      await sendInstantInstallNotification(false);
      await checkAndSendHalfHourPaAlert();
      await scheduleUpcomingOfflineTriggers();
    })());
  } else if (data.type === 'CHECK_PA_NOTIF' || data.type === 'CHECK_HOURLY_NOTIF' || data.type === 'CHECK_DAILY_NOTIF') {
    event.waitUntil((async () => {
      if (data.granted) {
        await setNotifState('notifPermissionGranted', true);
      }
      if (data.installed) {
        await setNotifState('appInstalled', true);
      }
      await checkAndSendHalfHourPaAlert();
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
        : [...CORE_ASSETS, ...PDF_ASSETS, ...PDFJS_ASSETS];
      await Promise.allSettled(urls.map((u) => cacheAssetSafely(cache, u)));
    })());
  }
});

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
      checkAndSendHalfHourPaAlert().then(() => scheduleUpcomingOfflineTriggers())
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

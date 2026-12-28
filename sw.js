// Service Worker 100% Hors-Ligne ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬ï¿½ Programme en 11ÃƒÆ’Ã‚Â¨me (VerjoOnlyElevenProgram)
// Compatible GitHub Pages, Serveur Python local, Vite PWA et PWABuilder Android APK
// Inclut : Cache Hors-Ligne (12 PDF Dessin + PDF.js + Audio PA ./pa-alert.wav) + Migration Offline
// + Alertes PA sans voix toutes les 15 minutes dÃƒÆ’Ã‚Â¨s 19h00 Madagascar (2026-12-05) pour l'examen du Lundi 07 dÃƒÆ’Ã‚Â©cembre 2026
// SynchronisÃƒÆ’Ã‚Â© avec Professeure LÃƒÆ’Ã‚Â©a (IA Hors-Ligne multi-langues) et la Narratrice gÃƒÆ’Ã‚Â©nÃƒÆ’Ã‚Â©rale

const CACHE_NAME = 'prog-11eme-offline-v144-email-required-numbered-mixed-photos';
const NOTIF_DB_NAME = 'verjo-eleven-notif-db';
const NOTIF_STORE_NAME = 'state';
const REVISION_COUNTDOWN_KEY = 'revisionCountdownV2';

const FIFTEEN_MIN_MS = 15 * 60 * 1000;
// 19h00m00s heure de Madagascar (UTC+3) le 05 dÃƒÆ’Ã‚Â©cembre 2026 = 16h00m00s UTC
const PA_ANCHOR_UTC_MS = Date.UTC(2026, 11, 5, 16, 0, 0, 0);
const PA_SCHEDULE_COUNT = 192; // 48 heures d'avance = 1 alerte toutes les 15 minutes
const MADA_OFFSET_MS = 3 * 60 * 60 * 1000;

// Fichiers essentiels mis en cache dÃƒÆ’Ã‚Â¨s l'installation (chemins relatifs ./)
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

// Uniquement les 12 PDF existants du programme Dessin (les PDF de rÃƒÆ’Ã‚Â©fÃƒÆ’Ã‚Â©rence Cours/GÃƒÆ’Ã‚Â©omÃƒÆ’Ã‚Â©trie ne sont jamais chargÃƒÆ’Ã‚Â©s)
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
  "panda1_78633843.pdf",
  "Gomme.pdf",
  "gomme.pdf",
  "Gomme1.pdf",
  "gomme1.pdf",
  "Gomme_af0824dc.pdf",
  "Gomme1_82122170.pdf"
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

// Alertes systÃƒÆ’Ã‚Â¨me PA (Public Address) toutes les 15 min ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬ï¿½ VerjoOnlyElevenProgram / Examen Lundi 07 dÃƒÆ’Ã‚Â©cembre 2026
const PA_SYSTEM_ALERTS = [
  {
    title: 'ALERTE PA Ãƒâ€šÃ‚Â· VerjoOnlyElevenProgram ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬ï¿½ Examen 07 DÃƒÆ’Ã‚Â©cembre 2026',
    body: "Protocole de rÃƒÆ’Ã‚Â©vision activÃƒÆ’Ã‚Â©. L'examen officiel commence Lundi 07 dÃƒÆ’Ã‚Â©cembre 2026. Ouvre VerjoOnlyElevenProgram maintenant.",
  },
  {
    title: 'SYSTÃƒÆ’Ã‹â€ ME PA Ãƒâ€šÃ‚Â· VerjoOnlyElevenProgram ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬ï¿½ Conjugaison & Verbe Avoir',
    body: "Cycle 15 minutes : rÃƒÆ’Ã‚Â©vise Ãƒâ€šÃ‚Â« On conjugue le verbe avoir au temps prÃƒÆ’Ã‚Â©sent Ãƒâ€šÃ‚Â» avant l'examen du Lundi 07 dÃƒÆ’Ã‚Â©cembre 2026.",
  },
  {
    title: 'COMMANDEMENT PA Ãƒâ€šÃ‚Â· VerjoOnlyElevenProgram ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬ï¿½ GÃƒÆ’Ã‚Â©omÃƒÆ’Ã‚Â©trie',
    body: "ContrÃƒÆ’Ã‚Â´le des lignes horizontales, verticales, brisÃƒÆ’Ã‚Â©es, courbes, perpendiculaires et parallÃƒÆ’Ã‚Â¨les pour Lundi 07 dÃƒÆ’Ã‚Â©cembre 2026.",
  },
  {
    title: 'BASE PA Ãƒâ€šÃ‚Â· VerjoOnlyElevenProgram ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬ï¿½ Calcul & ArithmÃƒÆ’Ã‚Â©tique',
    body: "SÃƒÆ’Ã‚Â©quence soustractions et dÃƒÆ’Ã‚Â©composition prÃƒÆ’Ã‚Âªte hors-ligne. ÃƒÆ’Ã¢â‚¬Â°preuves le Lundi 07 dÃƒÆ’Ã‚Â©cembre 2026.",
  },
  {
    title: 'DÃƒÆ’Ã¢â‚¬Â°FENSE EXAMEN Ãƒâ€šÃ‚Â· VerjoOnlyElevenProgram ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬ï¿½ Rappel 15 min',
    body: "Compte ÃƒÆ’Ã‚Â  rebours verrouillÃƒÆ’Ã‚Â© sur Lundi 07 dÃƒÆ’Ã‚Â©cembre 2026. Chaque session de 15 minutes renforce ta maÃƒÆ’Ã‚Â®trise.",
  },
  {
    title: 'SCAN SYSTÃƒÆ’Ã‹â€ ME Ãƒâ€šÃ‚Â· VerjoOnlyElevenProgram ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬ï¿½ FranÃƒÆ’Ã‚Â§ais & DictÃƒÆ’Ã‚Â©e',
    body: "VÃƒÆ’Ã‚Â©rifie l'orthographe, les articles dÃƒÆ’Ã‚Â©finis et la dictÃƒÆ’Ã‚Â©e prÃƒÆ’Ã‚Â©parÃƒÆ’Ã‚Â©e avant Lundi 07 dÃƒÆ’Ã‚Â©cembre 2026.",
  },
  {
    title: 'STATION PA Ãƒâ€šÃ‚Â· VerjoOnlyElevenProgram ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬ï¿½ LeÃƒÆ’Ã‚Â§ons de Chose & Anglais',
    body: "Passe en revue les animaux et les salutations en anglais. Examen Lundi 07 dÃƒÆ’Ã‚Â©cembre 2026.",
  },
  {
    title: 'PROTOCOLE OFFLINE Ãƒâ€šÃ‚Â· VerjoOnlyElevenProgram ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬ï¿½ Alerte Continue',
    body: "L'application reste prÃƒÆ’Ã‚Âªte sans connexion. RÃƒÆ’Ã‚Â©vise 10 minutes pour rÃƒÆ’Ã‚Â©ussir dÃƒÆ’Ã‚Â¨s Lundi 07 dÃƒÆ’Ã‚Â©cembre 2026 !",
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
  return Math.floor((utcMs - PA_ANCHOR_UTC_MS) / FIFTEEN_MIN_MS);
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
    await self.registration.showNotification('Bonne vacance ! ÃƒÂ°Ã…Â¸Ã…â€™Ã‚Â´', {
      body: 'La session de rÃƒÆ’Ã‚Â©vision est arrivÃƒÆ’Ã‚Â©e ÃƒÆ’Ã‚Â  son terme (vendredi ÃƒÆ’Ã‚Â  16 h 00, heure de Madagascar).',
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
    // TimestampTrigger non supportÃƒÆ’Ã‚Â© sur ce navigateur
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

  return self.registration.showNotification('Bonne vacance ! ÃƒÂ°Ã…Â¸Ã…â€™Ã‚Â´', {
    body: 'La pÃƒÆ’Ã‚Â©riode de rÃƒÆ’Ã‚Â©vision programmÃƒÆ’Ã‚Â©e jusquÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢au vendredi ÃƒÆ’Ã‚Â  16 h 00 (heure de Madagascar) est officiellement achevÃƒÆ’Ã‚Â©e.',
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

  return self.registration.showNotification('SYSTÃƒÆ’Ã‹â€ ME PA ACTIF Ãƒâ€šÃ‚Â· VerjoOnlyElevenProgram ÃƒÂ°Ã…Â¸Ã…Â¡Ã‚Â¨', {
    body: "Alertes PA programmÃƒÆ’Ã‚Â©es dÃƒÆ’Ã‚Â¨s 19h00 (Madagascar) puis toutes les 15 minutes jusqu'ÃƒÆ’Ã‚Â  l'examen du Lundi 07 dÃƒÆ’Ã‚Â©cembre 2026 !",
    icon: './pwa-192x192.png',
    badge: './pwa-192x192.png',
    sound: './pa-alert.wav',
    tag: 'verjo-pa-system-armed',
    renotify: true,
    requireInteraction: true,
    vibrate: [220, 90, 220, 90, 420],
    data: { url: './?pa_alert=1', slotIndex: 0 }
  });
}

// Envoi d'une alerte PA sans voix toutes les 15 minutes ÃƒÆ’Ã‚Â  partir de 19h00 Madagascar (2026-12-05)
async function checkAndSendQuarterHourPaAlert() {
  await checkAndSendRevisionEndNotification();
  if (!(await checkNotificationPermission())) return;

  const now = Date.now();
  if (now < PA_ANCHOR_UTC_MS) return;

  const currentSlot = getSlotIndex(now);
  const lastSlot = await getNotifState('lastPaSlotSent15m', -1);
  if (currentSlot <= lastSlot) return;

  const alertObj = PA_SYSTEM_ALERTS[((currentSlot % PA_SYSTEM_ALERTS.length) + PA_SYSTEM_ALERTS.length) % PA_SYSTEM_ALERTS.length];
  const slotClock = formatMadaSlotClock(PA_ANCHOR_UTC_MS + currentSlot * FIFTEEN_MIN_MS);

  await setNotifState('lastPaSlotSent15m', currentSlot);

  return self.registration.showNotification(`${alertObj.title} [${slotClock}]`, {
    body: alertObj.body,
    icon: './pwa-192x192.png',
    badge: './pwa-192x192.png',
    sound: './pa-alert.wav',
    tag: `verjo-pa-15m-${currentSlot}`,
    renotify: true,
    requireInteraction: true,
    vibrate: [220, 90, 220, 90, 450],
    data: {
      url: `./?pa_alert=1&slot=${currentSlot}`,
      slotIndex: currentSlot,
    }
  });
}

// Programmation de 192 dÃƒÆ’Ã‚Â©clencheurs locaux hors-ligne toutes les 15 minutes (48h d'avance) ÃƒÆ’Ã‚Â  partir de 19h00 Madagascar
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
      : Math.floor((now - PA_ANCHOR_UTC_MS) / FIFTEEN_MIN_MS) + 1;

    for (let i = 0; i < PA_SCHEDULE_COUNT; i++) {
      const slotIndex = firstFutureSlot + i;
      const fireAtMs = PA_ANCHOR_UTC_MS + slotIndex * FIFTEEN_MIN_MS;
      if (fireAtMs <= now + 5000) continue;

      const tag = `verjo-pa-15m-${slotIndex}`;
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
      await checkAndSendQuarterHourPaAlert();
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

    await setNotifState('lastPaSlotSent15m', slot);
    await self.registration.showNotification(title, {
      body,
      icon: './pwa-192x192.png',
      badge: './pwa-192x192.png',
      sound: './pa-alert.wav',
      tag: 'verjo-pa-push-' + slot,
      renotify: true,
      requireInteraction: true,
      vibrate: [220, 90, 220, 90, 450],
      data: { url, slotIndex: slot }
    });
  })());
});

self.addEventListener('periodicsync', (event) => {
  if (event.tag === 'verjo-pa-15m-reminder') {
    event.waitUntil(
      checkAndSendQuarterHourPaAlert().then(() => scheduleUpcomingOfflineTriggers())
    );
  }
});

self.addEventListener('sync', (event) => {
  if (event.tag === 'verjo-pa-15m-check') {
    event.waitUntil(
      checkAndSendQuarterHourPaAlert().then(() => scheduleUpcomingOfflineTriggers())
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
      await checkAndSendQuarterHourPaAlert();
      await scheduleUpcomingOfflineTriggers();
    })());
  } else if (data.type === 'CHECK_PA_NOTIF') {
    event.waitUntil((async () => {
      if (data.granted) {
        await setNotifState('notifPermissionGranted', true);
      }
      if (data.installed) {
        await setNotifState('appInstalled', true);
      }
      await checkAndSendQuarterHourPaAlert();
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
      checkAndSendQuarterHourPaAlert().then(() => scheduleUpcomingOfflineTriggers())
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
  // Les requÃƒÂªtes API contiennent des paramÃƒÂ¨tres de recherche : ne jamais les
  // mettre en cache avec ignoreSearch, sinon deux mots diffÃƒÂ©rents se mÃƒÂ©langent.
  if (isSameOrigin && lowPath.startsWith('/api/lexicon/')) {
    event.respondWith(fetch(event.request));
    return;
  }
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

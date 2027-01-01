// HTH Pack Contract: v1
//   control: sift-1.3
//   guide: https://howtoharden.com/guides/sift/#13-filter-the-web-beacon-to-named-fields
//   profile: L3
//   mode: read-only
//   requires: HTTPS site; file served from your site root as /sift-filter.js
// =============================================================================
// HTH Sift Control 1.3: Filter the Web Beacon to Named Fields
// Profile Level: L3 (Run)
// Frameworks: NIST SC-7, AC-4, PT-2
// Sift has no setting for this. It is a customer-side filter, so get Sift's
// written agreement first: its terms (sections 2.2 and 5.4(d)) require you to
// follow the documentation and not modify the service.
//   https://sift.com/legal-and-compliance/tos/
// Request shape read from the published script, version 122, on 2027-01-01:
//   GET https://hexagon-analytics.com/images/{random}.gif?{fields}
//   https://cdn.sift.com/js/s-122.js
// Field names are not documented by Sift and can change in any version.
// One file plays both parts: service worker, and the page code that waits for it.
// =============================================================================

// HTH Guide Excerpt: begin service-worker-filter
// The only fields allowed to leave the browser. Anything else is removed.
const NAMED_FIELDS = new Set([
  'bk', // your beacon key
  'tm', // time of the page view
  'r',  // random number that defeats caching
  'v',  // Sift script version
  'z',  // constant end marker
  'S',  // session ID, hashed by Sift's script
  'ui', // the user ID you set
  'uu', // visitor ID from the __ssid cookie
]);
const BEACON_HOST = 'hexagon-analytics.com';

// Returns the trimmed address, or null when the request has an unknown shape.
function trimBeacon(address) {
  const url = new URL(address);
  if (!/^\/images\/[^/]+\.gif$/.test(url.pathname)) return null;
  const kept = url.search.slice(1).split('&')
    .filter((pair) => NAMED_FIELDS.has(pair.split('=', 1)[0]));
  return `${url.origin}${url.pathname}?${kept.join('&')}`;
}

function onFetch(event) {
  const { hostname } = new URL(event.request.url);
  if (hostname !== BEACON_HOST && !hostname.endsWith(`.${BEACON_HOST}`)) return;
  const trimmed = event.request.method === 'GET' ? trimBeacon(event.request.url) : null;
  // Fail closed: a POST or a new path is dropped, not passed through.
  event.respondWith(trimmed
    ? fetch(trimmed, {
      mode: 'no-cors', credentials: 'omit', referrerPolicy: 'no-referrer', cache: 'no-store',
    })
    : Response.error());
}

if (typeof ServiceWorkerGlobalScope !== 'undefined') {
  self.addEventListener('install', () => self.skipWaiting());
  self.addEventListener('activate', (event) => event.waitUntil(self.clients.claim()));
  self.addEventListener('fetch', onFetch);
}
// HTH Guide Excerpt: end service-worker-filter

// HTH Guide Excerpt: begin wait-for-filter
// Page side. Resolves true only once the filter controls this page, so Sift is
// never loaded unfiltered (first visit, hard reload, private window, old browser).
async function siftFilterReady(timeoutMs = 5000) {
  if (!('serviceWorker' in navigator)) return false;
  await navigator.serviceWorker.register('/sift-filter.js', { scope: '/', updateViaCache: 'none' });
  if (navigator.serviceWorker.controller) return true;
  return new Promise((resolve) => {
    const timer = setTimeout(() => resolve(false), timeoutMs);
    navigator.serviceWorker.addEventListener('controllerchange', () => {
      clearTimeout(timer);
      resolve(true);
    }, { once: true });
  });
}

// Usage, with the functions from controls 1.1 and 1.2:
//   if (await siftFilterReady() && loadSift({ beaconKey, sessionId, userId })) {
//     sendCleanPageview(SIFT_PAGES.get(window.location.pathname));
//   }
// HTH Guide Excerpt: end wait-for-filter

// HTH Pack Contract: v1
//   control: sift-1.1
//   guide: https://howtoharden.com/guides/sift/#11-load-sift-only-on-pages-you-name
//   profile: L1
//   mode: read-only
//   requires: a browser page you control; your Sift beacon key
// =============================================================================
// HTH Sift Control 1.1: Load Sift Only on Pages You Name
// Profile Level: L1 (Crawl)
// Frameworks: NIST CM-7, PT-2, SI-12
// Sift's snippet and version-pinned form (read 2027-01-01):
//   https://developers.sift.com/docs/curl/javascript-api/overview
// Sift's own snippet loads on every page that carries it and records a page
// view straight away. This loader starts the script only on the exact paths
// listed, and records nothing by itself: control 1.2 sends the page view.
// =============================================================================

// HTH Guide Excerpt: begin named-pages-loader
// Exact path -> the one fixed title that page is allowed to have.
// A path that is not listed here never contacts Sift.
const SIFT_PAGES = new Map([
  ['/signup', 'Sign up'],
  ['/login', 'Log in'],
  ['/checkout', 'Checkout'],
]);

// Sift publishes the version and its hash together. Change both at once (3.1).
const SIFT_SCRIPT = {
  src: 'https://cdn.sift.com/js/s-122.js',
  integrity: 'sha256-bClyCuF8tVAo5Tt+KAWu1vAtLUDo5XNbn88wfff5jZo=',
};

function loadSift({ beaconKey, sessionId, userId = '' }) {
  if (!SIFT_PAGES.has(window.location.pathname)) return false;

  const queue = (window._sift = window._sift || []);
  queue.push(['_setAccount', beaconKey]);
  // Use opaque IDs. Sift accepts an email address here, so never pass one.
  queue.push(['_setUserId', userId]);
  queue.push(['_setSessionId', sessionId]);

  const script = document.createElement('script');
  script.src = SIFT_SCRIPT.src;
  script.integrity = SIFT_SCRIPT.integrity;
  script.crossOrigin = 'anonymous';
  document.body.appendChild(script);
  return true;
}
// HTH Guide Excerpt: end named-pages-loader
